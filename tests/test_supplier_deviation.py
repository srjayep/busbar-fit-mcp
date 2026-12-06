import json
import unittest
from pathlib import Path

from busbar_mcp.agents.supplier_deviation import run_demo


class SupplierDeviationTest(unittest.IsolatedAsyncioTestCase):
    def disposition(self):
        path = Path(__file__).resolve().parents[1] / "fixtures/sample_disposition.json"
        return json.loads(path.read_text(encoding="utf-8"))

    async def test_workflow_pauses_before_assessing_delivery(self):
        report = await run_demo("DEV-017")
        self.assertEqual(report["status"], "awaiting_engineering_and_quality_disposition")
        trace = report["intake"]["evidence"]
        self.assertEqual(len(trace["serials"]), 12)
        self.assertEqual(trace["part_number"], "BB-218")
        self.assertEqual(trace["lot_id"], "BB-218-L17")
        self.assertEqual(trace["connector_part_number"], "CON-350")
        self.assertEqual(trace["rack_revision"], "B")
        self.assertIn("RACK-012", trace["serials"])
        self.assertFalse(report["engineering"]["evidence"]["process_matches"])
        self.assertNotIn("supply_chain", report)

    async def test_complete_disposition_drives_delivery_risk(self):
        report = await run_demo("DEV-017", self.disposition())
        self.assertEqual(report["status"], "delivery_impact_assessed")
        impact = report["supply_chain"]["evidence"]
        self.assertEqual(impact["counts"], {"cleared": 5, "rework": 4, "hold": 3})
        self.assertEqual(sum(unit["delivery_status"].startswith("at_risk") for unit in impact["units"]), 5)

    async def test_pending_inspection_cannot_be_cleared(self):
        disposition = self.disposition()
        disposition["decisions"]["RACK-012"] = "cleared"
        report = await run_demo("DEV-017", disposition)
        self.assertEqual(report["status"], "tool_rejected_request")
        self.assertNotIn("evidence", report["supply_chain"])
