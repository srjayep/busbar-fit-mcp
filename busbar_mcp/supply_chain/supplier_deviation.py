"""Deterministic records and release checks for a synthetic supplier deviation."""

import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
INSPECTION_FOR_DECISION = {"cleared": "conforms", "rework": "rework_required", "hold": "pending"}


def get_case(case_id: str) -> dict:
    case = json.loads((FIXTURES / "supplier_deviation.json").read_text(encoding="utf-8"))
    if case["case_id"] != case_id:
        raise ValueError(f"Unknown sample deviation: {case_id}")
    return case


def trace_lot(case_id: str) -> dict:
    case = get_case(case_id)
    return {
        "case_id": case_id,
        "source": "Synthetic supplier and serial genealogy fixture",
        "notice": case["notice"],
        "part_number": case["part_number"],
        "lot_id": case["lot_id"],
        "busbar_revision": case["revision"],
        "connector_part_number": case["connector_part_number"],
        "rack_revision": case["rack_revision"],
        "serials": [unit["serial"] for unit in case["units"] if unit["busbar_lot"] == case["lot_id"]],
    }


def review_evidence(case_id: str) -> dict:
    case = get_case(case_id)
    units = [
        {"serial": unit["serial"], "inspection": unit["inspection"]}
        for unit in case["units"] if unit["busbar_lot"] == case["lot_id"]
    ]
    return {
        "case_id": case_id,
        "revision": case["revision"],
        "part_number": case["part_number"],
        "connector_part_number": case["connector_part_number"],
        "rack_revision": case["rack_revision"],
        "approved_process": case["approved_process"],
        "reported_process": case["reported_process"],
        "process_matches": case["approved_process"] == case["reported_process"],
        "requires_engineering_and_quality_review": True,
        "units": units,
    }


def delivery_impact(case_id: str, disposition: dict) -> dict:
    case = get_case(case_id)
    if disposition.get("case_id") != case_id:
        raise ValueError("Disposition must reference the deviation being reviewed.")
    reviewers = disposition.get("reviewers")
    if not isinstance(reviewers, dict) or any(
        not isinstance(reviewers.get(role), str) or not reviewers[role].strip()
        for role in ("engineering", "quality")
    ):
        raise ValueError("Engineering and quality reviewer names are required.")

    units = [unit for unit in case["units"] if unit["busbar_lot"] == case["lot_id"]]
    decisions = disposition.get("decisions")
    if not isinstance(decisions, dict) or set(decisions) != {unit["serial"] for unit in units}:
        raise ValueError("Provide one disposition for every affected serial number.")

    counts = dict.fromkeys(INSPECTION_FOR_DECISION, 0)
    delivery = []
    for unit in units:
        serial = unit["serial"]
        decision = decisions[serial]
        if not isinstance(decision, str) or INSPECTION_FOR_DECISION.get(decision) != unit["inspection"]:
            raise ValueError(f"Disposition for {serial} conflicts with the sample inspection evidence.")
        counts[decision] += 1
        expected = unit["estimated_rework_complete"]
        if decision == "cleared":
            status = "eligible_for_delivery_review"
        elif decision == "hold":
            status = "at_risk_pending_inspection"
        elif expected and expected <= unit["scheduled_delivery"]:
            status = "conditional_on_rework_and_reinspection"
        else:
            status = "at_risk_rework_after_delivery_date"
        delivery.append({
            "serial": serial,
            "rack_revision": unit["rack_revision"],
            "disposition": decision,
            "delivery_status": status,
            "scheduled_delivery": unit["scheduled_delivery"],
            "estimated_rework_complete": expected,
        })

    return {
        "case_id": case_id,
        "as_of": case["as_of"],
        "source": "Simulated plan using the provided demo disposition",
        "reviewers": reviewers,
        "counts": counts,
        "units": delivery,
    }
