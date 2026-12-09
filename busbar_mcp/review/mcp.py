"""MCP tools for research and case progression, with approval in the human workspace."""

from mcp.server.fastmcp import FastMCP

from busbar_mcp.review.api import service
from busbar_mcp.review.evidence import retrieve
from busbar_mcp.review.service import Inputs, context

server = FastMCP("busbar-shipment-review")


@server.tool()
def open_review(inputs: Inputs, note: str = "") -> dict:
    """Open a shipment review with confirmed inputs. Notes may produce unconfirmed proposals."""
    case = service().write(inputs=inputs.model_dump(exclude_unset=True), note=note)
    return {"id": case["id"], "version": case["version"], **context(case), "missing": case["missing"]}


@server.tool()
def resume_review(case_id: str, version: int, note: str = "", retry: bool = False) -> dict:
    """Attach a note for extraction or retry failed work. Confirm evidence in the web workspace."""
    case = service().write(case_id=case_id, version=version, note=note,
                           action="retry" if retry else "update")
    return {"id": case_id, "version": case["version"], **context(case),
            "missing": case["missing"], "errors": case["errors"]}


@server.tool()
def review_context(case_id: str) -> dict:
    """Get bounded case context and cited excerpts."""
    case = service().get(case_id)
    return {"version": case["version"], **context(case)}


@server.tool()
def search_review_documents(query: str, change_id: str) -> list[dict]:
    """Search synthetic engineering and supply documents for cited excerpts."""
    return retrieve(query[:2000], change_id, service().models.embeddings)


if __name__ == "__main__":
    server.run()
