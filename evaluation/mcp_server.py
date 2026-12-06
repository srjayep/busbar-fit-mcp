"""Serve one synthetic case for agent evaluation over MCP stdio."""

import argparse
import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from evaluation.generate import fit_labels

SUPPLY_FIELDS = (
    "available_inventory",
    "open_purchase_order_quantity",
    "customer_build_date",
    "po_arrival_date",
    "build_demand",
    "change_requires_release_review",
)


def make_server(case):
    server = FastMCP("busbar-evaluation")

    @server.tool()
    def compare_busbar_fit(change_id: str, part_number: str) -> dict:
        """Run the engineering clearance check for the named change and busbar."""
        if (change_id, part_number) != (
            case["engineering_change_id"],
            case["part_number"],
        ):
            raise ValueError("No engineering data for this change and part")
        return {
            "part_revision": case["part_revision"],
            "minimum_clearance_mm": case["minimum_clearance_mm"],
            **fit_labels(case["geometry"]),
        }

    @server.tool()
    def get_supply_inputs(change_id: str) -> dict:
        """Retrieve inventory, purchase order timing, build demand and release review flag."""
        if change_id != case["engineering_change_id"]:
            raise ValueError("No supply data for this change")
        return {field: case[field] for field in SUPPLY_FIELDS}

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    args = parser.parse_args()
    make_server(json.loads(args.case.read_text(encoding="utf-8"))).run(
        transport="stdio"
    )


if __name__ == "__main__":
    main()
