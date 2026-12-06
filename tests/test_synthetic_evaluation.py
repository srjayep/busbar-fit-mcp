import json
import sys
import unittest
from collections import Counter
from datetime import date
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from evaluation.evaluate import PROPERTIES, score
from evaluation.generate import fit_labels, make_scenario


class SyntheticEvaluationTests(unittest.TestCase):
    def test_corpus_has_unique_changes_and_boundary_cases(self):
        rng = Random(4172)
        rows = [
            make_scenario(i, rng, "direct", date(2026, 12, 11)) for i in range(1000)
        ]
        self.assertEqual(len({row["engineering_change_id"] for row in rows}), 1000)
        self.assertEqual(
            set(Counter(row["fit_status"] for row in rows)),
            {
                "fits_section",
                "interference",
                "below_clearance_requirement",
                "missing_data",
            },
        )
        self.assertEqual(
            {row["shipment_risk"] for row in rows},
            {
                "covered_in_simulation",
                "at_risk",
                "unconfirmed",
                "awaiting_approval",
            },
        )
        self.assertEqual(rows[4]["final_clearance_mm"], 0.5)
        self.assertEqual(rows[4]["fit_status"], "fits_section")
        self.assertEqual(rows[7]["final_clearance_mm"], 0)
        self.assertEqual(rows[7]["fit_status"], "below_clearance_requirement")
        for row in rows:
            self.assertTrue(
                all(
                    row[field] == value
                    for field, value in fit_labels(row["geometry"]).items()
                )
            )

    def test_missing_answer_key_is_distinct_from_explicit_null(self):
        row = make_scenario(3, Random(3), "direct", date(2026, 12, 11))
        answer = {field: row[field] for field in PROPERTIES}
        self.assertTrue(all(score(row, answer).values()))
        del answer["final_clearance_mm"]
        self.assertFalse(score(row, answer)["final_clearance_mm"])
        answer["engineering_approval_required"] = 1
        self.assertFalse(score(row, answer)["engineering_approval_required"])


class EvaluationMCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_eval_server_returns_missing_fit_and_supply_evidence(self):
        row = make_scenario(3, Random(3), "direct", date(2026, 12, 11))
        with TemporaryDirectory() as directory:
            case = Path(directory) / "case.json"
            case.write_text(
                json.dumps(
                    {key: value for key, value in row.items() if key not in PROPERTIES}
                ),
                encoding="utf-8",
            )
            params = StdioServerParameters(
                command=sys.executable, args=["-m", "evaluation.mcp_server", str(case)]
            )
            async with (
                stdio_client(params) as (reader, writer),
                ClientSession(reader, writer) as client,
            ):
                await client.initialize()
                fit_result = await client.call_tool(
                    "compare_busbar_fit",
                    {
                        "change_id": row["engineering_change_id"],
                        "part_number": row["part_number"],
                    },
                )
                supply_result = await client.call_tool(
                    "get_supply_inputs",
                    {
                        "change_id": row["engineering_change_id"],
                    },
                )
                self.assertFalse(fit_result.isError)
                fit = fit_result.structuredContent or json.loads(
                    fit_result.content[0].text
                )
                self.assertEqual(fit["fit_status"], "missing_data")
                self.assertIsNone(fit["final_clearance_mm"])
                self.assertFalse(supply_result.isError)
                supply = supply_result.structuredContent or json.loads(
                    supply_result.content[0].text
                )
                self.assertEqual(supply["build_demand"], row["build_demand"])
                self.assertNotIn("shipment_risk", supply)
