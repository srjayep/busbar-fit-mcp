"""Deterministic engineering fixture used by the CLI and MCP server."""

import json
from pathlib import Path

FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "demo.json"
DEMO = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def get_change_request(change_id: str) -> dict:
    try:
        change = DEMO["changes"][change_id]
    except KeyError:
        raise ValueError(f"Unknown sample change request: {change_id}") from None
    return {"change_id": change_id, **change}


def get_released_part(part_number: str) -> dict:
    part = DEMO["part"]
    if part_number != part["part_number"]:
        raise ValueError(f"Unknown sample part: {part_number}")
    return dict(part)


def evaluate_section(rack: dict, part: dict, minimum_clearance: float) -> dict:
    offset = rack["slot_centerline_mm"] - part["centerline_mm"]
    clearance = (rack["slot_height_mm"] - part["mating_edge_height_mm"]) / 2 - abs(offset)
    if clearance < 0:
        status = "interference"
    elif clearance < minimum_clearance:
        status = "below_clearance_requirement"
    else:
        status = "fits_section"
    return {
        "rack_revision": rack["rack_revision"],
        "slot_shift_from_busbar_mm": offset,
        "signed_edge_clearance_mm": round(clearance, 3),
        "status": status,
    }


def compare_fit(change_id: str, part_number: str) -> dict:
    change = get_change_request(change_id)
    part = get_released_part(part_number)
    if change["part_number"] != part_number:
        raise ValueError(f"{part_number} is outside the scope of {change_id}")
    workflow = DEMO["workflow"]
    minimum = workflow["minimum_edge_clearance_mm"]
    return {
        "source": "Synthetic fixture and 2D calculation",
        "change_id": change_id,
        "part_number": part_number,
        "part_revision": part["revision"],
        "workflow": dict(workflow),
        "before": evaluate_section(change["before"], part, minimum),
        "after": evaluate_section(change["after"], part, minimum),
        "disposition": "Demonstration only. Engineering verification required.",
    }
