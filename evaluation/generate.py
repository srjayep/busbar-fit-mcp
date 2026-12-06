"""Generate labeled synthetic requests without changing the demo fixture."""

import argparse
import gzip
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from random import Random

from busbar_mcp.engineering.fit import DEMO, evaluate_section

STYLES = ("direct", "urgent", "planning", "engineering")
REQUESTS = {
    "direct": "Can we ship the busbars for the {date} build after the bracket change?",
    "urgent": "The {date} build is approaching. Please confirm whether to hold shipment.",
    "planning": "For our {date} build, check fit and tell us whether stock and incoming orders cover demand.",
    "engineering": "Please review the revised connector bracket for the {date} build. What needs Engineering sign-off?",
}
MINIMUM = DEMO["workflow"]["minimum_edge_clearance_mm"]


def fit_labels(geometry):
    part, before, after = (geometry[key] for key in ("part", "before", "after"))
    original = evaluate_section(before, part, MINIMUM)
    revised = evaluate_section(after, part, MINIMUM) if after is not None else None
    return {
        "original_clearance_mm": original["signed_edge_clearance_mm"],
        "final_clearance_mm": revised["signed_edge_clearance_mm"] if revised else None,
        "fit_status": revised["status"] if revised else "missing_data",
    }


def shipment_labels(status, inputs):
    needs_approval = (
        status != "fits_section" or inputs["change_requires_release_review"]
    )
    if status in {"interference", "below_clearance_requirement"}:
        risk = "at_risk"
    elif status == "missing_data" or inputs["available_inventory"] is None:
        risk = "unconfirmed"
    else:
        incoming = (
            inputs["open_purchase_order_quantity"]
            if inputs["po_arrival_date"]
            and inputs["po_arrival_date"] <= inputs["customer_build_date"]
            else 0
        )
        coverage = inputs["available_inventory"] + incoming
        risk = (
            "at_risk"
            if coverage < inputs["build_demand"]
            else ("awaiting_approval" if needs_approval else "covered_in_simulation")
        )
    return {"shipment_risk": risk, "engineering_approval_required": needs_approval}


def make_scenario(index, rng, style, start_date, clearance_quarter_mm=None):
    change_id = f"SYN-CR-{index + 1:04}"
    part_number = f"BB-SYN-{100 + index % 40}"
    revision = "ABCD"[index // 40 % 4]
    movement_kind = index % 8
    original = (
        rng.randint(8, 24) if clearance_quarter_mm is None else clearance_quarter_mm
    ) / 4
    movement = (
        original - 1,
        original + 1,
        original - 0.25,
        None,
        original - 0.5,
        -(original + 0.5),
        0,
        original,
    )[movement_kind]
    baseline_offset = rng.choice((-0.5, -0.25, 0, 0.25, 0.5))
    if movement is not None:
        movement *= -1 if baseline_offset < 0 else 1
    part_rng = Random(f"{part_number}-{revision}")
    centerline = part_rng.choice((-0.25, 0, 0.25))
    height = part_rng.choice((1.5, 2, 2.5, 3))
    before = {
        "rack_revision": "B",
        "slot_height_mm": height + 2 * (original + abs(baseline_offset)),
        "slot_centerline_mm": centerline + baseline_offset,
    }
    after = (
        None
        if movement is None
        else {
            **before,
            "rack_revision": "C",
            "slot_centerline_mm": before["slot_centerline_mm"] + movement,
        }
    )
    geometry = {
        "part": {"centerline_mm": centerline, "mating_edge_height_mm": height},
        "before": before,
        "after": after,
    }
    build_date = start_date + timedelta(days=rng.randrange(45))
    inputs = {
        "available_inventory": None if index % 11 == 0 else rng.randrange(121),
        "open_purchase_order_quantity": rng.randrange(81),
        "customer_build_date": build_date.isoformat(),
        "po_arrival_date": None
        if index % 5 == 0
        else (build_date + timedelta(days=rng.randint(-5, 6))).isoformat(),
        "build_demand": rng.randint(15, 100),
        "change_requires_release_review": index % 3 == 0,
    }
    labels = fit_labels(geometry)
    request = f"For {change_id}, check {part_number} Rev {revision}. "
    if movement is None:
        request += "The revised bracket offset is still missing. "
    elif movement == 0:
        request += "The bracket position is unchanged. "
    else:
        direction = "up" if movement > 0 else "down"
        request += f"The mounting bracket moved {abs(movement):g} mm {direction}. "
    return {
        "engineering_change_id": change_id,
        "part_number": part_number,
        "part_revision": revision,
        "rack_assembly": f"RACK-SYN-{index % 12 + 1:02}",
        "connector_part_number": f"CON-SYN-{index % 7 + 1:02}",
        "bracket_movement_mm": movement,
        "minimum_clearance_mm": MINIMUM,
        "geometry": geometry,
        **inputs,
        **labels,
        **shipment_labels(labels["fit_status"], inputs),
        "request_style": style,
        "customer_request": request
        + REQUESTS[style].format(date=build_date.isoformat()),
    }


def read_jsonl(path):
    open_file = gzip.open if path.suffix == ".gz" else open
    with open_file(path, "rt", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=4172)
    parser.add_argument(
        "--start-date", type=date.fromisoformat, default=date(2026, 12, 11)
    )
    parser.add_argument(
        "--designer-samples", type=Path, help="JSONL exported by Data Designer"
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be positive")
    rng = Random(args.seed)
    style_rng = Random(args.seed)
    samples = None
    if args.designer_samples:
        samples = read_jsonl(args.designer_samples)
        if len(samples) < args.count:
            parser.error("--designer-samples must provide at least --count rows")
        for sample in samples[: args.count]:
            quarters = sample.get("clearance_quarter_mm")
            if (
                sample.get("request_style") not in STYLES
                or type(quarters) not in (int, float)
                or not 8 <= quarters <= 24
                or quarters != int(quarters)
            ):
                parser.error("--designer-samples contains an invalid sampler record")
    rows = []
    for index in range(args.count):
        style, clearance = (
            (samples[index]["request_style"], samples[index]["clearance_quarter_mm"])
            if samples is not None
            else (style_rng.choice(STYLES), None)
        )
        rows.append(make_scenario(index, rng, style, args.start_date, clearance))
    write_jsonl(args.output, rows)
    print(
        json.dumps(
            {
                "rows": len(rows),
                "fit_status": Counter(row["fit_status"] for row in rows),
                "shipment_risk": Counter(row["shipment_risk"] for row in rows),
                "requires_approval": sum(
                    row["engineering_approval_required"] for row in rows
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
