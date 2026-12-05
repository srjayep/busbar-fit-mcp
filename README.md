# Busbar Fit MCP

A local MVP for the engineering question: **Can the same busbar fit after a customer moves the rack connector bracket up 5 mm?**

The project exposes a read-only MCP server, a command-line demo, synthetic fixtures, and tests. Codex is the AI host. The MCP server retrieves the inputs and runs the comparison. The calculation uses a simplified 2D cross-section and cannot validate a real rack or replace a Creo review.

## Run on a Mac

Install Python 3.12+ using an approved distribution. From the extracted repository folder:

```bash
python3 demo.py
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

The first command uses only Python's standard library. The other commands install and test the official Python MCP SDK. No cloud services, engineering licenses, or AI API keys are needed for the local calculation or MCP test. Codex uses your existing Codex access.

| Sample | Busbar | Change | Expected result |
|---|---|---|---|
| CR-4172 | BB-218 Rev D | Slot moves up 5 mm | 4 mm clearance before, 1 mm overlap after |
| CR-4173 | BB-218 Rev D | Slot moves up 1 mm | 4 mm clearance before, 3 mm clearance after |

Run the second case with `python3 demo.py CR-4173 BB-218`.

## Connect to Codex

From inside the project folder, with the Codex CLI installed:

```bash
codex mcp add busbar-fit -- "$PWD/.venv/bin/python" "$PWD/fit_server.py"
codex mcp list
codex
```

In that new Codex session, try:

> Use the busbar-fit MCP tools. Look up change CR-4172, released part BB-218, and the fit workflow. Compare the previous and revised rack revisions and explain where the overlap appears. Cite the input revisions and label the result as a simulated 2D fit check.

| Tool | What it returns |
|---|---|
| `get_change_request` | Before and after rack revisions and slot geometry |
| `get_released_part` | Busbar revision and mating edge geometry |
| `get_fit_workflow` | Calculation method and minimum clearance requirement |
| `compare_busbar_fit` | Signed edge clearance and status for both revisions |

The comparison uses half the difference between slot height and mating edge height, minus the absolute centerline offset. A negative result indicates 2D overlap. A result below the minimum but at least zero indicates insufficient clearance. The model assumes a rigid busbar, a rectangular symmetric slot at the mating face, and no connector float, rotation, or insertion-path constraints.

## Publish to GitHub

The archive includes the initial Git commit. Extract it, open the extracted project folder, and sign in with GitHub CLI. The command below creates a **private** repository under your authenticated account and pushes the commit. Use a different name if that account already has this repository name.

```bash
gh auth login
gh repo create busbar-fit-mcp --private --source=. --remote=origin --push
```

GitHub Actions is configured to run the tests on macOS and Ubuntu on push and pull requests.

## Connect to real engineering systems later

Replace the synthetic lookup with a read-only PLM integration that preserves revision and project permissions. Replace the 2D comparison with jobs on an approved, licensed Creo worker. Keep the same change, part, and workflow identifiers in the MCP results, and attach the actual CAD report for engineering sign-off. The demo contains only synthetic data.
