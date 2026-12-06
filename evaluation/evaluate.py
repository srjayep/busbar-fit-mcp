"""Score Codex on engineering evidence and the demo shipment policy."""

import argparse
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluation.generate import read_jsonl, write_jsonl

FIT_STATUSES = [
    "fits_section",
    "interference",
    "below_clearance_requirement",
    "missing_data",
]
RISKS = ["covered_in_simulation", "at_risk", "unconfirmed", "awaiting_approval"]
PROPERTIES = {
    "original_clearance_mm": {"type": "number"},
    "final_clearance_mm": {"type": ["number", "null"]},
    "fit_status": {"type": "string", "enum": FIT_STATUSES},
    "shipment_risk": {"type": "string", "enum": RISKS},
    "engineering_approval_required": {"type": "boolean"},
}
SCHEMA = {
    "type": "object",
    "properties": PROPERTIES,
    "required": list(PROPERTIES),
    "additionalProperties": False,
}
TOOLS = {"compare_busbar_fit", "get_supply_inputs"}
POLICY = """Use the busbar_eval MCP tools compare_busbar_fit and get_supply_inputs.
Use the tool's clearance and fit status as returned. A missing revised clearance stays null.
Engineering approval is required for any fit status other than fits_section,
or when the change requires release review.
Interference or below_clearance_requirement means at_risk.
Otherwise, missing fit data or unknown inventory means unconfirmed.
For a confirmed fit and known inventory, count open purchase orders only when a
known arrival date is on or before the build date. If coverage falls short of
build demand, return at_risk. If covered but approval is required, return
awaiting_approval. Otherwise return covered_in_simulation. These are demo labels.
Return only the requested structured result."""


def score(case, answer):
    checks = {}
    for field in PROPERTIES:
        expected = case[field]
        actual = answer.get(field)
        if field not in answer:
            checks[field] = False
        elif type(expected) in (int, float):
            checks[field] = type(actual) in (int, float) and math.isclose(
                actual, expected, rel_tol=0, abs_tol=0.001
            )
        else:
            checks[field] = type(actual) is type(expected) and actual == expected
    return checks


def run_codex(case, workspace, timeout):
    workspace.mkdir()
    schema_path = workspace / "schema.json"
    schema_path.write_text(json.dumps(SCHEMA), encoding="utf-8")
    answer_path = workspace / "answer.json"
    case_path = workspace / "case.json"
    case_path.write_text(
        json.dumps(
            {key: value for key, value in case.items() if key not in PROPERTIES}
        ),
        encoding="utf-8",
    )
    repo_root = Path(__file__).resolve().parents[1]
    command = [
        "codex",
        "exec",
        "--ephemeral",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "--cd",
        str(workspace),
        "--json",
        "--output-schema",
        str(schema_path),
        "--output-last-message",
        str(answer_path),
        "-c",
        f"mcp_servers.busbar_eval.command={json.dumps(sys.executable)}",
        "-c",
        "mcp_servers.busbar_eval.args="
        + json.dumps(["-m", "evaluation.mcp_server", str(case_path)]),
        "-c",
        f"mcp_servers.busbar_eval.cwd={json.dumps(str(repo_root))}",
        "-c",
        "mcp_servers.busbar_eval.required=true",
        "-",
    ]
    result = subprocess.run(
        command,
        input=POLICY + "\n\nCustomer request:\n" + case["customer_request"],
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode or not answer_path.is_file():
        raise RuntimeError(
            result.stderr.strip()[-1500:] or f"Codex exit code {result.returncode}"
        )
    calls = set()
    for line in result.stdout.splitlines():
        event = json.loads(line)
        item = event.get("item", {})
        if (
            event["type"] == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "busbar_eval"
            and item.get("status") == "completed"
            and not item.get("error")
        ):
            calls.add(item["tool"])
    return json.loads(answer_path.read_text(encoding="utf-8")), calls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.limit < 1 or args.timeout < 1:
        parser.error("--limit and --timeout must be positive")
    rows = read_jsonl(args.dataset)[: args.limit]
    if not rows:
        parser.error("dataset is empty")
    reports = []
    with TemporaryDirectory(prefix="busbar-eval-") as temp:
        for index, case in enumerate(rows):
            report = {
                "engineering_change_id": case["engineering_change_id"],
                "passed": False,
            }
            try:
                answer, calls = run_codex(case, Path(temp) / str(index), args.timeout)
                checks = score(case, answer)
                checks["used_required_tools"] = TOOLS <= calls
                report.update(
                    answer=answer,
                    tools=sorted(calls),
                    checks=checks,
                    passed=all(checks.values()),
                )
            except (
                OSError,
                RuntimeError,
                ValueError,
                subprocess.TimeoutExpired,
            ) as error:
                report["error"] = str(error)
            reports.append(report)
            print(json.dumps(report), flush=True)
    write_jsonl(args.output, reports)
    correct = Counter(
        field
        for report in reports
        for field, ok in report.get("checks", {}).items()
        if ok
    )
    print(
        json.dumps(
            {
                "evaluated": len(reports),
                "passed": sum(r["passed"] for r in reports),
                "correct_by_field": dict(correct),
            },
            indent=2,
        )
    )
    return 0 if all(report["passed"] for report in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
