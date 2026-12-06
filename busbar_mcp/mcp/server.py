"""Expose the busbar demo as MCP tools over stdio."""

from mcp.server.fastmcp import FastMCP

from busbar_mcp.engineering import fit
from busbar_mcp.integrations.engineering_demo import run_integration
from busbar_mcp.supply_chain import supplier_deviation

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
    """Simulate DesignVault evidence and export the fit cross section for 3Dverse."""
    return await run_integration(change_id, part_number)


@server.tool()
def trace_supplier_lot(case_id: str) -> dict:
    """Find the synthetic supplier notice and affected serials for DEV-017."""
    return supplier_deviation.trace_lot(case_id)


@server.tool()
def review_supplier_deviation(case_id: str) -> dict:
    """Compare the approved and reported processes and retrieve inspection evidence."""
    return supplier_deviation.review_evidence(case_id)


@server.tool()
def assess_supplier_delivery(case_id: str, disposition: dict) -> dict:
    """Assess delivery risk using an explicitly supplied demo disposition for all affected units."""
    return supplier_deviation.delivery_impact(case_id, disposition)


def main():
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
