"""Run the fit fixture and export a side-by-side OpenUSD scene."""

import argparse
import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from busbar_mcp.engineering import fit


async def search_designvault(query: str) -> dict:
    """Search the configured DesignVault under its supplied identity."""
    url = os.environ.get("DESIGNVAULT_MCP_URL", "")
    authorization = os.environ.get("DESIGNVAULT_AUTHORIZATION", "")
    endpoint = urlsplit(url)
    if endpoint.scheme != "https" or not endpoint.hostname or endpoint.username is not None or not authorization:
        raise ValueError("Set an HTTPS DESIGNVAULT_MCP_URL and DESIGNVAULT_AUTHORIZATION.")
    headers = {"Authorization": authorization}
    csrf = os.environ.get("DESIGNVAULT_XSRF_TOKEN")
    if csrf:
        headers.update({"X-XSRF-TOKEN": csrf, "Cookie": f"XSRF-TOKEN={csrf}"})

    async with asyncio.timeout(30):
        async with streamablehttp_client(url, headers=headers) as (reader, writer, _):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                tool_name = os.environ.get("DESIGNVAULT_SEARCH_TOOL")
                available_tools = (await session.list_tools()).tools
                if tool_name:
                    matches = [item for item in available_tools if item.name == tool_name]
                else:
                    matches = [
                        item for item in available_tools
                        if item.name == "search_documents" or item.name.endswith("_search_documents")
                    ]
                if len(matches) != 1:
                    raise ValueError("Set DESIGNVAULT_SEARCH_TOOL to an advertised document search tool.")
                tool, = matches
                query_field = os.environ.get("DESIGNVAULT_QUERY_FIELD", "query")
                if query_field not in tool.inputSchema.get("properties", {}):
                    raise ValueError("Set DESIGNVAULT_QUERY_FIELD to the search argument exposed by your server.")
                result = await session.call_tool(tool.name, {query_field: query})
                if result.isError:
                    raise RuntimeError("DesignVault document search failed.")
                return {
                    "source": "Live DesignVault document search",
                    "result": result.model_dump(mode="json", exclude_none=True),
                }


def cube(name, position, size, color):
    return f"""        def Cube "{name}" {{
            double size = 1
            double3 xformOp:translate = {position}
            double3 xformOp:scale = {size}
            uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
            color3f[] primvars:displayColor = [{color}]
        }}
"""


def build_geometry(change: dict, part: dict) -> dict:
    """Describe the fixture in millimeters for both the browser and OpenUSD."""
    geometry = {}
    for side in ("before", "after"):
        rack = change[side]
        center = rack["slot_centerline_mm"]
        half_slot = rack["slot_height_mm"] / 2
        boxes = [
            ("CopperBusbar", (-5, part["centerline_mm"], 0),
             (20, part["mating_edge_height_mm"], 6), (0.8, 0.36, 0.13)),
        ]
        for wall, direction in (("LowerHousing", -1), ("UpperHousing", 1)):
            boxes.append((wall, (5, center + direction * (half_slot + 2), 0),
                          (14, 4, 8), (0.25, 0.37, 0.5)))
        geometry[side] = {
            "boxes": boxes,
            "busbar_height_mm": part["mating_edge_height_mm"],
            "slot_height_mm": rack["slot_height_mm"],
        }
    return geometry


def build_scene(geometry: dict, report: dict) -> str:
    """Export the shared geometry as a side-by-side OpenUSD stage."""
    scene = '#usda 1.0\n(\n    defaultPrim = "BusbarFit"\n    metersPerUnit = 0.001\n    upAxis = "Y"\n)\n\ndef Xform "BusbarFit" {\n'
    for side, x in (("before", -18), ("after", 18)):
        scene += f'    def Xform "{side.title()}" {{\n'
        scene += f'        custom double signedClearanceMm = {report[side]["signed_edge_clearance_mm"]}\n'
        for name, (cx, cy, cz), size, color in geometry[side]["boxes"]:
            scene += cube(name, (x + cx, cy, cz), size, color)
        scene += "    }\n"
    return scene + "}\n"


async def run_integration(change_id: str, part_number: str, live_designvault: bool = False) -> dict:
    report = fit.compare_fit(change_id, part_number)
    change = fit.get_change_request(change_id)
    part = fit.get_released_part(part_number)
    report["designvault"] = (
        await search_designvault(f"{change_id} {part_number} clearance requirement and design change")
        if live_designvault else {
            "source": "Simulated DesignVault evidence",
            "change_summary": change["summary"],
            "part_revision": part["revision"],
            "minimum_clearance_mm": report["workflow"]["minimum_edge_clearance_mm"],
        }
    )
    geometry = build_geometry(change, part)
    return {"report": report, "geometry": geometry, "openusd_scene": build_scene(geometry, report)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("change_id", nargs="?", default="CR-4172")
    parser.add_argument("part_number", nargs="?", default="BB-218")
    parser.add_argument("--scene", type=Path, default=Path("busbar-fit.usda"))
    parser.add_argument("--live-designvault", action="store_true")
    args = parser.parse_args()
    try:
        result = asyncio.run(run_integration(args.change_id, args.part_number, args.live_designvault))
        args.scene.write_text(result["openusd_scene"], encoding="utf-8")
    except (ValueError, OSError, RuntimeError, TimeoutError) as error:
        parser.error(str(error))
    print(json.dumps(result["report"], indent=2))


if __name__ == "__main__":
    main()
