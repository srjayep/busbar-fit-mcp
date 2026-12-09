import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
    import langgraph.graph
except ModuleNotFoundError as exc:
    if exc.name not in {"fastapi", "langgraph"}:
        raise
    raise unittest.SkipTest("Install requirements-review.txt to test the optional workspace.") from exc

from busbar_mcp.engineering.fit import compare_fit
from busbar_mcp.review.api import app, service
from busbar_mcp.review.evidence import Models, retrieve
from busbar_mcp.review.service import Conflict, ReviewService, context


SUPPLY = {"demand": 30, "eligible_stock": 20, "confirmed_inbound": 10,
          "required_date": "2026-12-11", "arrival_date": "2026-12-11"}
SCOPE = {"change_id": "CR-4172", "part_number": "BB-218"}


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "case.sqlite"
        self.review = ReviewService(self.path, Models({}))

    def test_failed_fit_resume_scope_change_and_approval(self):
        calls = []

        def intermittent(change, part):
            calls.append(change)
            if len(calls) < 3:
                raise ConnectionError("transient")
            return compare_fit(change, part)

        self.review.fit_tool = intermittent
        case = self.review.write(inputs={**SCOPE, **SUPPLY})
        self.assertEqual(case["status"], "tool_error")
        self.assertEqual(len(calls), 2)
        self.assertEqual(case["results"]["supply"]["coverage"], 30)
        # Reopen from disk and retry only failed work.
        reopened = ReviewService(self.path, Models({}), intermittent)
        case = reopened.write(case_id=case["id"], version=case["version"], action="retry")
        self.assertEqual(case["recommendation"], "hold_fit")
        self.assertEqual(case["results"]["fit"]["after"]["signed_edge_clearance_mm"], -1)
        self.assertEqual(sum(e["action"] == "supply" for e in case["audit"]), 1)
        with self.assertRaises(Conflict):
            reopened.write(case_id=case["id"], version=case["version"], action="approve")
        case = reopened.write(case_id=case["id"], version=case["version"], inputs={"change_id": "CR-4173"})
        self.assertEqual(case["status"], "needs_information")
        self.assertNotIn("coverage", case["results"]["supply"])
        case = reopened.write(case_id=case["id"], version=case["version"], inputs=SUPPLY)
        version = case["version"]
        case = reopened.write(case_id=case["id"], version=version, action="approve")
        self.assertEqual(case["recommendation"], "eligible_for_shipment_review")
        with self.assertRaises(Conflict):
            reopened.write(case_id=case["id"], version=version, action="hold")

    def test_retrieval_surfaces_both_revision_sources_and_bounds_context(self):
        excerpts = retrieve("CR-4172 bracket moves mm", "CR-4172")
        self.assertTrue(any("5 mm" in e["excerpt"] and "released" in e["citation"] for e in excerpts))
        self.assertTrue(any("4 mm" in e["excerpt"] and "SUPPLIER-NOTE" in e["citation"] for e in excerpts))
        case = self.review.write(inputs=SCOPE)
        self.assertLessEqual(len(json.dumps(context(case)).encode()), 4096)

    def test_small_model_proposes_and_large_model_repairs_and_selects(self):
        class FakeModels(Models):
            def __init__(self):
                super().__init__({})
                self.planner_calls = 0

            def chat(self, role, instruction, payload):
                if role == "SMALL":
                    return {"demand": 30}
                self.planner_calls += 1
                return {"tool": "ineligible" if self.planner_calls == 1 else payload["eligible"][-1]}

        review = ReviewService(self.path, FakeModels())
        case = review.write(inputs=SCOPE, note="Demand is 30.")
        self.assertEqual(case["proposals"], {"demand": 30})
        self.assertNotIn("demand", case["inputs"])
        self.assertTrue(any(e.get("error") == "ValueError" for e in case["audit"]))
        self.assertEqual(next(e["action"] for e in case["audit"]
                              if e["action"] in ("fit", "supply", "retrieve")), "supply")
        case = review.write(case_id=case["id"], version=case["version"], action="confirm")
        self.assertEqual(case["inputs"]["demand"], 30)
        self.assertFalse(case["proposals"])
        with self.assertRaises(ValueError):
            review.write(note="private@example.org")

    def test_http_workspace_and_version_conflict(self):
        service.cache_clear()
        self.addCleanup(service.cache_clear)
        with patch.dict("os.environ", {"BUSBAR_REVIEW_DB": str(self.path)}, clear=True):
            client = TestClient(app)
            self.assertIn("Busbar shipment review", client.get("/").text)
            created = client.post("/cases", json={"inputs": SCOPE})
            self.assertEqual(created.status_code, 201)
            case = created.json()
            url = f'/cases/{case["id"]}'
            self.assertEqual(client.get(url).json()["version"], 1)
            self.assertEqual(client.post(url, json={"version": 0}).status_code, 409)
            self.assertEqual(client.post("/cases", json={"note": "private@example.org"}).status_code, 422)
