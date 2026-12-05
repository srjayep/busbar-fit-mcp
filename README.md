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

If you already cloned the repository, open Terminal in your existing `busbar-fit-mcp` folder and run `git pull --ff-only` to get the latest files.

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

#### What the first demo is checking

Imagine looking straight at the connector opening. The opening is 10 mm high, and the copper edge that enters it is 2 mm high. The busbar stays centered at 0 mm for the whole demo. Only the slot moves.

| Dimension or result | Original rack Rev B | Revised rack Rev C |
|---|---:|---:|
| Connector opening, bottom to top | −5 to +5 mm | 0 to +10 mm |
| Copper edge, bottom to top | −1 to +1 mm | −1 to +1 mm |
| Clearance at the closest edge | 4 mm | −1 mm |
| Tool status | `fits_section` | `interference` |

In Rev B, the entire copper edge lies inside the opening and has 4 mm of clearance on each side. In Rev C, the opening starts at 0 mm, so the copper edge extends 1 mm below it into the area occupied by the housing in this simplified model.

The second case, `CR-4173`, shows why the amount of movement matters. A 1 mm shift leaves 3 mm at the closest edge, above the demo's 0.5 mm minimum. A clearance between 0 and 0.5 mm returns `below_clearance_requirement`.

To see how the demo handles an unknown request, run `python3 demo.py UNKNOWN BB-218`. The CLI reports that the change is unknown and exits with an error.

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

#### What Codex gets from MCP

| Tool call | What the demo returns |
|---|---|
| `get_change_request(change_id="CR-4172")` | The 5 mm bracket change, before rack Rev B, and after rack Rev C |
| `get_released_part(part_number="BB-218")` | Busbar Rev D, its 2 mm mating edge, and its fixed centerline |
| `get_fit_workflow()` | The 2D cross-section method and the 0.5 mm minimum clearance |
| `compare_busbar_fit(change_id="CR-4172", part_number="BB-218")` | The calculated clearance and status for both rack revisions |

The report Codex writes should read roughly like this:

> **Simulated result for CR-4172.** Busbar BB-218 Rev D fits rack Rev B with 4 mm of clearance. In rack Rev C, the slot has moved 5 mm and the copper edge overlaps the housing by 1 mm. This is a 2D fixture result. Engineering verification is required before deciding whether to reuse the part.

Codex uses the tool results to write the explanation. Both the CLI and MCP server use the same calculation in [fit.py](fit.py) with sample data from [fixtures/demo.json](fixtures/demo.json).

The comparison uses half the difference between slot height and mating edge height, minus the absolute centerline offset. A negative result indicates 2D overlap. A result below the minimum but at least zero indicates insufficient clearance. The model assumes a rigid busbar, a rectangular symmetric slot at the mating face, and no connector float, rotation, or insertion-path constraints.

GitHub Actions is configured to run the tests on macOS and Ubuntu on push and pull requests.

## Connect to real engineering systems later

Replace the synthetic lookup with a read-only PLM integration that preserves revision and project permissions. Replace the 2D comparison with jobs on an approved, licensed Creo worker. Keep the same change, part, and workflow identifiers in the MCP results, and attach the actual CAD report for engineering sign-off. The demo contains only synthetic data.
