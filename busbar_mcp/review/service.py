"""Persistent LangGraph workflow and human review controls."""

import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone
from time import monotonic
from typing import TypedDict
from uuid import uuid4

import httpx
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError

from busbar_mcp.engineering.fit import compare_fit
from busbar_mcp.review.evidence import Models, retrieve


class Conflict(Exception):
    pass


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    change_id: str | None = Field(default=None, pattern=r"^CR-\d+$", max_length=24)
    part_number: str | None = Field(default=None, pattern=r"^BB-\d+$", max_length=24)
    required_date: date | None = None
    demand: StrictInt | None = Field(default=None, gt=0)
    eligible_stock: StrictInt | None = Field(default=None, ge=0)
    confirmed_inbound: StrictInt | None = Field(default=None, ge=0)
    arrival_date: date | None = None


class State(TypedDict):
    case: dict


IDENTIFIERS = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\b\d{3}-\d{2}-\d{4}\b")
TRANSIENT = (httpx.TimeoutException, httpx.NetworkError, TimeoutError, ConnectionError)
TOOLS = ("retrieve", "fit", "supply")
FIELDS = tuple(Inputs.model_fields)


def record(case, action, **metadata):
    case["audit"].append({"at": datetime.now(timezone.utc).isoformat(),
                          "action": action, **metadata})


def context(case):
    payload = {"inputs": case["inputs"], "status": case["status"],
               "fit": case["results"].get("fit"), "supply": case["results"].get("supply"),
               "citations": [], "recent_actions": [e["action"] for e in case["audit"][-6:]]}
    for citation in case["results"].get("retrieve", [])[:3]:
        payload["citations"].append(citation)
        if len(json.dumps(payload).encode()) > 4096:
            payload["citations"].pop()
            break
    return payload


def supply_check(inputs):
    required = ("required_date", "demand", "eligible_stock", "confirmed_inbound")
    missing = [field for field in required if inputs.get(field) is None]
    if inputs.get("confirmed_inbound") and not inputs.get("arrival_date"):
        missing.append("arrival_date")
    if missing:
        return {"missing": missing}
    inbound = (inputs["confirmed_inbound"] if inputs.get("arrival_date")
               and inputs["arrival_date"] <= inputs["required_date"] else 0)
    coverage = inputs["eligible_stock"] + inbound
    return {"coverage": coverage, "shortfall": max(0, inputs["demand"] - coverage), "missing": []}


class ReviewService:
    def __init__(self, path, models=None, fit_tool=compare_fit):
        self.path = path
        self.models = models or Models(os.environ)
        self.fit_tool = fit_tool
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        builder = StateGraph(State)
        builder.add_node("plan", self.plan)
        for tool in TOOLS:
            builder.add_node(tool, self.tool_node(tool))
            builder.add_edge(tool, "plan")
        builder.add_node("review", self.review)
        builder.add_edge(START, "plan")
        builder.add_conditional_edges("plan", lambda state: state["case"]["next"],
                                      {name: name for name in (*TOOLS, "review")})
        builder.add_edge("review", END)
        self.graph = builder.compile()

    def model(self, case, role, template, instruction, data, validate):
        start = monotonic()
        for attempt in range(2):
            try:
                output = self.models.chat(role, instruction, data)
                value = validate(output) if output is not None else None
                record(case, template, input_bytes=len(json.dumps(data).encode()),
                       elapsed_ms=round((monotonic()-start)*1000), attempt=attempt+1,
                       outcome="ok" if output is not None else "offline")
                return value
            except (*TRANSIENT, httpx.HTTPStatusError, KeyError, ValueError, TypeError, IndexError) as exc:
                record(case, template, error=type(exc).__name__, attempt=attempt+1,
                       input_bytes=len(json.dumps(data).encode()),
                       elapsed_ms=round((monotonic()-start)*1000))
                instruction += " Return exactly the requested JSON schema with no extra keys."
        return None

    def propose(self, case, note):
        if len(note) > 2000 or IDENTIFIERS.search(note):
            raise ValueError("Use a short note without email addresses or personal identifiers.")
        if not note.strip():
            return {}
        return self.model(case, "SMALL", "extract_v1",
                          f"Extract only explicit values into a JSON object. Allowed keys: {FIELDS}. "
                          "Use ISO dates and integer quantities. Omit unknowns.",
                          {"untrusted_note": note},
                          lambda output: {k: v for k, v in Inputs.model_validate(output)
                                          .model_dump(mode="json", exclude_none=True).items()
                                          if case["inputs"].get(k) is None}) or {}

    def plan(self, state):
        case = state["case"]
        scope = all(case["inputs"].get(k) for k in ("change_id", "part_number"))
        eligible = [t for t in TOOLS if t not in case["results"] and t not in case["errors"]
                    and (scope or t == "supply")]
        case["next"] = "review"
        if eligible:
            def select(output):
                if not isinstance(output, dict) or set(output) != {"tool"} or output["tool"] not in eligible:
                    raise ValueError("Ineligible tool")
                return output["tool"]

            case["next"] = self.model(case, "LARGE", "plan_v1",
                                      'Choose one eligible tool. Return {"tool":"name"}.',
                                      {"eligible": eligible, "context": context(case)}, select) or eligible[0]
        return {"case": case}

    def tool_node(self, name):
        def run(state):
            case = state["case"]
            inputs = case["inputs"]
            start = monotonic()
            for attempt in range(2):
                try:
                    if name == "retrieve":
                        result = retrieve(f'{inputs["change_id"]} {inputs["part_number"]} bracket '
                                          'clearance drawing approval', inputs["change_id"],
                                          self.models.embeddings)
                    elif name == "fit":
                        result = self.fit_tool(inputs["change_id"], inputs["part_number"])
                    else:
                        result = supply_check(inputs)
                    case["results"][name] = result
                    record(case, name, attempt=attempt+1, outcome="ok",
                           elapsed_ms=round((monotonic()-start)*1000),
                           **({"citation_count": len(result)} if name == "retrieve" else {}))
                    break
                except (*TRANSIENT, httpx.HTTPStatusError, ValueError, TypeError, KeyError) as exc:
                    record(case, name, attempt=attempt+1, error=type(exc).__name__,
                           elapsed_ms=round((monotonic()-start)*1000))
                    retryable = isinstance(exc, TRANSIENT) or (
                        isinstance(exc, httpx.HTTPStatusError)
                        and (exc.response.status_code == 429 or exc.response.status_code >= 500)
                    )
                    if attempt or not retryable:
                        case["errors"][name] = str(exc) if name == "fit" and isinstance(exc, ValueError) else (
                            f"{name} tool unavailable. Retry the case."
                        )
                        break
            return {"case": case}
        return run

    def review(self, state):
        case = state["case"]
        fit = case["results"].get("fit", {})
        supply = case["results"].get("supply", {})
        case["missing"] = [k for k in ("change_id", "part_number") if not case["inputs"].get(k)]
        case["missing"] += supply.get("missing", [])
        case["status"] = (
            "tool_error" if case["errors"] else
            "needs_information" if case["missing"] or case["proposals"] else
            "awaiting_review" if case["approval"] is None else "reviewed"
        )
        blocked = fit.get("after", {}).get("status") != "fits_section"
        case["recommendation"] = (
            "hold_fit" if fit and blocked else
            "hold_supply" if supply.get("shortfall") else
            "hold_review" if case["status"] != "reviewed" or case["approval"] != "approve" else
            "eligible_for_shipment_review"
        )
        record(case, "checkpoint", status=case["status"], recommendation=case["recommendation"])
        return {"case": case}

    def get(self, case_id):
        with closing(sqlite3.connect(self.path)) as db:
            return self.load(db, case_id)

    @staticmethod
    def load(db, case_id):
        row = db.execute("SELECT data FROM reviews WHERE id = ?", (case_id,)).fetchone()
        if row is None:
            raise LookupError("Case not found")
        return json.loads(row[0])

    def write(self, *, case_id=None, version=None, inputs=None, note="", action="update"):
        if action not in {"update", "confirm", "dismiss", "retry", "approve", "hold"}:
            raise ValueError("Unknown action")
        if not case_id and action != "update":
            raise ValueError("Create the case before taking an action.")
        updates = Inputs.model_validate(inputs or {}).model_dump(mode="json", exclude_unset=True)
        if action != "update" and (updates or note):
            raise ValueError("Submit evidence updates separately from a review action.")
        case = self.get(case_id) if case_id else {
            "id": uuid4().hex, "version": 0, "inputs": {}, "results": {}, "errors": {},
            "proposals": {}, "approval": None, "status": "new", "audit": [],
        }
        if case_id and version != case["version"]:
            raise Conflict("Case changed. Reload before continuing.")
        if action in {"approve", "hold"}:
            if case["status"] != "awaiting_review":
                raise Conflict("Resolve missing evidence and tool failures before review.")
            if action == "approve" and case["results"]["fit"]["after"]["status"] != "fits_section":
                raise Conflict("Engineering cannot approve an incompatible configuration.")
            case["approval"] = action
        if action == "confirm":
            updates = case["proposals"].copy()
        if action in {"confirm", "dismiss"}:
            case["proposals"] = {}
        if updates:
            changed = {key for key, value in updates.items() if case["inputs"].get(key) != value}
            scoped = bool(changed & {"change_id", "part_number"})
            if scoped:
                case["results"].clear()
                case["errors"].clear()
                case["proposals"].clear()
                for key in FIELDS[2:]:
                    case["inputs"].pop(key, None)
            elif changed:
                case["results"].pop("supply", None)
                case["errors"].pop("supply", None)
            if changed:
                case["approval"] = None
                for key in updates:
                    case["proposals"].pop(key, None)
                record(case, "inputs_changed", fields=sorted(changed))
            case["inputs"].update(updates)
        if action == "retry":
            case["errors"].clear()
        case["proposals"].update(self.propose(case, note))
        if case["proposals"]:
            case["approval"] = None
        record(case, action)
        case = self.graph.invoke({"case": case}, config={"recursion_limit": 15})["case"]
        case["version"] += 1
        with closing(sqlite3.connect(self.path)) as db, db:
            if case_id:
                result = db.execute(
                    "UPDATE reviews SET data=? WHERE id=? AND json_extract(data,'$.version')=?",
                    (json.dumps(case), case_id, version),
                )
                if result.rowcount != 1:
                    raise Conflict("Case changed. Reload before continuing.")
            else:
                db.execute("INSERT INTO reviews VALUES (?, ?)", (case["id"], json.dumps(case)))
        return case
