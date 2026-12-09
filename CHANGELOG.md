# Changelog

## Unreleased

### Added

- Local FastAPI shipment review workspace and a review MCP server for case intake, search, retries, and saved case context.
- LangGraph workflow with SQLite case checkpoints, review pauses, bounded tool retries, and scope-change invalidation.
- Configurable large-model tool selection, small-model evidence proposals, and optional neural embeddings. Offline mode supports the deterministic demo.
- Cited hybrid retrieval over synthetic engineering and supply documents, including conflicting revision evidence.
- Engineering approval and hold actions, fit-based approval controls, supply coverage checks, and a case audit trail.
- Workflow, retrieval, and API regression tests and a GitHub Actions test workflow.

### Documentation

- README benefits and a complete Friday shipment example from intake through human review.
- Local setup and model configuration in the [shipment review guide](docs/shipment-review.md).
