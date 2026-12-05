# Busbar Fit MCP

A local MVP for the engineering question: **Can the same busbar fit after a customer moves the rack connector bracket up 5 mm?**

The project exposes a read-only MCP server, a command-line demo, synthetic fixtures, and tests. Codex is the AI host. The MCP server retrieves the inputs and runs the comparison. The calculation uses a simplified 2D cross-section and cannot validate a real rack or replace a Creo review.

## Run the demo on a Mac

Use Python 3.12 or newer. You also need GitHub CLI (`gh`) to clone this private repository. Install it with `brew install gh` if you use Homebrew. The Codex CLI is needed only for the MCP demo in step 3.

### 1. Clone the private repository

Open Terminal and sign in as `srjayep`. When prompted, choose **GitHub.com**, **HTTPS**, and **Login with a web browser**.

```bash
gh auth login
gh repo clone srjayep/busbar-fit-mcp
cd busbar-fit-mcp
```

If you already cloned the repository, open Terminal in your existing `busbar-fit-mcp` folder.

### 2. Run the 5 mm example

```bash
python3 demo.py
```

In the JSON output, look for `before.signed_edge_clearance_mm: 4.0` and `after.signed_edge_clearance_mm: -1.0`. The status changes from `fits_section` to `interference`. The negative number means the parts overlap by 1 mm in the simulated cross-section.

The local calculation uses only Python's standard library. It runs without cloud services, AI API keys, or a Creo license.

| Sample | Busbar | Change | Expected result |
|---|---|---|---|
| CR-4172 | BB-218 Rev D | Slot moves up 5 mm | 4 mm clearance before, 1 mm overlap after |
| CR-4173 | BB-218 Rev D | Slot moves up 1 mm | 4 mm clearance before, 3 mm clearance after |

Run the second case with `python3 demo.py CR-4173 BB-218`.

### 3. Connect the MCP server to Codex

Run these commands from inside the project folder. They install the MCP dependency in a local virtual environment, run the tests, and register the server with Codex.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
codex mcp add busbar-fit -- "$PWD/.venv/bin/python" "$PWD/fit_server.py"
codex mcp list
```

Confirm `busbar-fit` appears in the list, then start a new session with `codex` and enter:

> Use the busbar-fit MCP tools. Look up change CR-4172, released part BB-218, and the fit workflow. Compare the previous and revised rack revisions and explain where the overlap appears. Cite the input revisions and label the result as a simulated 2D fit check.

| Tool | What it returns |
|---|---|
| `get_change_request` | Before and after rack revisions and slot geometry |
| `get_released_part` | Busbar revision and mating edge geometry |
| `get_fit_workflow` | Calculation method and minimum clearance requirement |
| `compare_busbar_fit` | Signed edge clearance and status for both revisions |

The comparison uses half the difference between slot height and mating edge height, minus the absolute centerline offset. A negative result indicates 2D overlap. A result below the minimum but at least zero indicates insufficient clearance. The model assumes a rigid busbar, a rectangular symmetric slot at the mating face, and no connector float, rotation, or insertion-path constraints.

GitHub Actions is configured to run the tests on macOS and Ubuntu on push and pull requests.

## Connect to real engineering systems later

Replace the synthetic lookup with a read-only PLM integration that preserves revision and project permissions. Replace the 2D comparison with jobs on an approved, licensed Creo worker. Keep the same change, part, and workflow identifiers in the MCP results, and attach the actual CAD report for engineering sign-off. The demo contains only synthetic data.
