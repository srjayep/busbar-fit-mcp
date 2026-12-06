import json
import sys
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from busbar_mcp.engineering.fit import compare_fit, evaluate_section


class FitTest(unittest.TestCase):
    def test_5mm_shift(self):
        report = compare_fit("CR-4172", "BB-218")
        self.assertEqual(report["before"]["signed_edge_clearance_mm"], 4.0)
        self.assertEqual(report["after"]["signed_edge_clearance_mm"], -1.0)
        self.assertEqual(report["after"]["status"], "interference")

    def test_small_shift_fits(self):
        self.assertEqual(compare_fit("CR-4173", "BB-218")["after"]["status"], "fits_section")

    def test_touching_is_below_required_clearance(self):
        rack = {"rack_revision": "T", "slot_centerline_mm": 4, "slot_height_mm": 10}
        part = {"centerline_mm": 0, "mating_edge_height_mm": 2}
        self.assertEqual(evaluate_section(rack, part, 0.5)["status"], "below_clearance_requirement")

    def test_unknown_change(self):
        with self.assertRaises(ValueError):
            compare_fit("unknown", "BB-218")


class MCPTest(unittest.IsolatedAsyncioTestCase):
    async def test_agent_can_discover_and_call_the_fit_tool(self):
        script = Path(__file__).resolve().parents[1] / "fit_server.py"
        params = StdioServerParameters(command=sys.executable, args=[str(script)])
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
            await client.initialize()
            tools = await client.list_tools()
            self.assertEqual(
                {tool.name for tool in tools.tools},
                {
                    "get_change_request", "get_released_part", "get_fit_workflow",
                    "compare_busbar_fit", "export_busbar_fit_scene",
                    "trace_supplier_lot", "review_supplier_deviation", "assess_supplier_delivery",
                },
            )
            response = await client.call_tool(
                "compare_busbar_fit", {"change_id": "CR-4172", "part_number": "BB-218"}
            )
            self.assertFalse(response.isError)
            self.assertEqual((response.structuredContent or json.loads(response.content[0].text))["after"]["status"], "interference")
            error = await client.call_tool(
                "compare_busbar_fit", {"change_id": "invalid", "part_number": "BB-218"}
            )
            self.assertTrue(error.isError)

            scene = await client.call_tool(
                "export_busbar_fit_scene", {"change_id": "CR-4172", "part_number": "BB-218"}
            )
            self.assertFalse(scene.isError)
            payload = scene.structuredContent or json.loads(scene.content[0].text)
            self.assertEqual(payload["report"]["before"]["signed_edge_clearance_mm"], 4)
            self.assertEqual(payload["report"]["after"]["signed_edge_clearance_mm"], -1)
            self.assertIn('def Xform "After"', payload["openusd_scene"])
