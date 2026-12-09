# Agentic shipment review

Busbar Fit MCP adds a local review workspace for the Friday shipment decision. The existing fit calculator supplies geometric evidence. Supply inputs and engineering approval come from the reviewer.

## Start the workspace

From the repository root, using Python 3.12 and the project's virtual environment:

```sh
.venv/bin/python -m pip install -r requirements-review.txt
.venv/bin/python -m uvicorn busbar_mcp.review.api:app --host 127.0.0.1 --port 8081
```

Open http://127.0.0.1:8081. Try change `CR-4172`, part `BB-218`, required date `2026-12-11`, demand 30, eligible stock 20, inbound 10 and arrival `2026-12-11`. The tool reports 1 mm of interference. Record an engineering hold. To try a fit that passes, change the request to `CR-4173` and re-enter supply evidence for the new scope. Approve the fit to make the case eligible for shipment review. The workspace never releases an order.

Keep the case ID to reopen it later. FastAPI and the MCP service share `BUSBAR_REVIEW_DB` (default `busbar-reviews.sqlite3` in the current directory). Use the same absolute database path when running them from different directories.

```sh
.venv/bin/python -m busbar_mcp.review.mcp
```

The review MCP server exposes case intake, retries, bounded context, and cited search. Use the web workspace to confirm proposals and record a decision. The existing fit MCP server remains available separately.

## Model and evidence settings

Offline mode runs the eligible tools in a fixed order and uses hashed vectors with keyword search. Notes require a configured small model to produce proposals. Set the following variables as needed for OpenAI-compatible local or hosted endpoints. Set each URL to the API base (typically ending in `/v1`).

| Role | Model setting | Endpoint setting | Optional credential |
| --- | --- | --- | --- |
| Large model for tool selection | `BUSBAR_LARGE_MODEL` | `BUSBAR_LARGE_URL` | `BUSBAR_LARGE_KEY` |
| Small model for extracting proposed fields | `BUSBAR_SMALL_MODEL` | `BUSBAR_SMALL_URL` | `BUSBAR_SMALL_KEY` |
| Neural embedding model | `BUSBAR_EMBED_MODEL` | `BUSBAR_EMBED_URL` | `BUSBAR_EMBED_KEY` |

The planner receives recent actions and up to three cited excerpts in a 4 KiB case-context budget. LangGraph branches over eligible tools, limits retries and model-output repair, and stops at a saved case checkpoint for human review or missing information. A scope change clears fit, citation, and supply evidence tied to the old change. Completed tools are preserved when a different tool fails. SQLite saves the checkpoint at the end of each request.

The synthetic document library chunks and ranks cited passages by keyword and vector similarity, prefers passages relevant to the active change in reranking, then returns short excerpts. The CR-4172 supplier note conflicts with the released drawing. Reviewers can see both passages. The released fixture drives the calculation.

## Audit and deployment

The case audit logs input field names, tool outcomes, timing, citation counts and model attempt metadata. The note filter screens common identifier patterns and raw notes are excluded from the case database. The workspace is a localhost demo for synthetic data. Hosted model endpoints receive the data required for their role. Production needs authenticated reviewers, access controls, document ingestion from approved sources, and live supply connectors. AWS deployment and GPU hosting are future work.

Run the workflow, retrieval, and API checks with:

```sh
.venv/bin/python -m unittest discover -s tests -v
```
