"""Expose the busbar demo as MCP tools over stdio."""

from mcp.server.fastmcp import FastMCP

import fit
from integration_demo import run_integration

server = FastMCP("busbar-fit")


@server.tool()
def get_change_request(change_id: str) -> dict:
    """Read a synthetic change request such as CR-4172 and its assembly revisions."""
    return fit.get_change_request(change_id)


@server.tool()
def get_released_part(part_number: str) -> dict:
    """Return revision and mating edge dimensions for the synthetic part BB-218."""
    return fit.get_released_part(part_number)


@server.tool()
def get_fit_workflow() -> dict:
    """Describe the local 2D fit check and its minimum clearance requirement."""
    return dict(fit.DEMO["workflow"])


@server.tool()
def compare_busbar_fit(change_id: str, part_number: str) -> dict:
    """Compare the before and after rack revisions with the same busbar."""
    return fit.compare_fit(change_id, part_number)


@server.tool()
async def export_busbar_fit_scene(change_id: str, part_number: str) -> dict:
    """Simulate Windchill evidence and export the fit cross section for Omniverse."""
    return await run_integration(change_id, part_number)


if __name__ == "__main__":
    server.run(transport="stdio")
