# Busbar Fit MCP

A local MVP for the engineering question: **Can the same busbar fit after a customer moves the rack connector bracket up 5 mm?**

The project exposes a read-only MCP server, a command-line demo, synthetic fixtures, and tests. Codex is the AI host. The MCP server retrieves the inputs and runs the comparison. The calculation uses a simplified 2D cross-section and cannot validate a real rack or replace a Creo review.

## AI architecture

```mermaid
flowchart TD
    engineer["Engineer"]
    codex["Codex CLI · AI agent"]
    mcp["Busbar MCP server · fit_server.py"]
    terminal["Local CLI · demo.py"]
    engine["2D fit and clearance rules · fit.py"]
    fixtures["Sample revisions · fixtures/demo.json"]

    engineer -->|"Ask about CR-4172"| codex
    codex <-->|"Tool calls and results over stdio"| mcp
    codex -->|"Explain the fit result"| engineer
    engineer -->|"Run the demo"| terminal
    mcp -->|"Run the comparison"| engine
    terminal -->|"Run the same comparison"| engine
    engine -->|"Read rack and busbar revisions"| fixtures
```

- **Codex is the AI agent.** It interprets the engineer's question, chooses which MCP tools to call, and explains the returned evidence.
- **The MCP server exposes the tools.** It receives tool calls from Codex over standard input and output and returns revision data, workflow details, or the fit result.
- **The fit engine calculates the result.** It compares the sample geometry and applies the clearance rules. The direct CLI demo calls this same code without a Codex session.

See [the proposed Creo workflow](#how-the-creo-check-and-engineering-sign-off-would-work) for the production geometry check and engineer sign-off.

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

![ORv3 busbar and connector product images alongside the simulated 5 mm shift and 1 mm overlap](docs/images/busbar-fit-5mm.png)

The upper images show a [Molex ORv3 rack busbar assembly](https://www.molex.com/en-us/industries-applications/power-for-data-center) and a [TE ORv3 IT Gear Input Connector](https://www.opencompute.org/products/653/te-connectivity-it-gear-input-connector). The lower section uses the demo's synthetic dimensions. It assumes a 5 mm offset **across the mating opening**. Movement along a vertical rack rail is a different check. Actual fit and cross-vendor compatibility require the applicable part drawings and assembly model.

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

## How the Creo check and engineering sign-off would work

The picture above shows the MVP's 2D calculation. In a production workflow, a licensed Creo worker would evaluate the actual 3D assembly and attach the evidence for an engineer to review.

```mermaid
flowchart TD
    A["Codex agent retrieves revisions"] --> B{"Inputs and mounting references confirmed?"}
    B -->|No| C["Engineer resolves missing or ambiguous inputs"]
    C --> B
    B -->|Yes| D["Creo compares both assemblies"]
    D --> E{"Rule engine evaluates CAD evidence"}
    E -->|Collision or below threshold| F["Flag fit issue"]
    E -->|Evidence missing| G["Mark check incomplete"]
    E -->|Required checks pass| H["Mark checks passed"]
    F --> I["Agent drafts evidence brief"]
    G --> I
    H --> I
    I --> J["Engineer reviews and records disposition"]
```

1. **Prepare the assemblies.** The agent retrieves the original rack Rev B, revised rack Rev C, and released busbar Rev D. A CAD engineer confirms the mating references and model configuration if the job cannot resolve them.
2. **Check both racks in Creo.** Use the same busbar revision in both assemblies. Run [Global Interference](https://support.ptc.com/help/creo/creo_pma/r12/usascii/fundamentals/fundamentals/To_Display_Global_Interference_Information.html) to find overlapping components and [Global Clearance](https://support.ptc.com/help/creo/creo_pma/r12/usascii/fundamentals/fundamentals/To_Display_Global_Clearance_Information.html) to identify components within the specified clearance. Save the report and an image of the highlighted area. If installation movement matters, check the insertion path separately. A check at a single assembly position covers that position.
3. **Apply the rules and prepare the brief.** The rule engine reads the CAD result and the approved clearance requirement. The AI summarizes the outcome and links the original evidence. If the CAD result is missing, the brief shows **Check incomplete**.
4. **Review and decide.** The engineer verifies the exact revisions, mounting assumptions, and CAD evidence. They record whether to reuse the busbar, revise it, or request more checks. The agent keeps that disposition pending until the reviewer acts.

### What the rules decide

The MVP implements its rules directly in [fit.py](fit.py). In the proposed Creo workflow, the same decision pattern would use the 3D interference and clearance evidence and a requirement from the released engineering specification.

| Evidence | Rule result | Next action |
|---|---|---|
| The 2D model reports negative clearance, or Creo reports overlap in the checked position | Interference | Show the location and affected part pair for review |
| No overlap, but clearance is below the required minimum | Below clearance requirement | Flag the gap for engineering review |
| The evidence satisfies the required checks | Checks passed | Send the evidence for engineering sign-off |
| A required input or result is missing | Check incomplete | Identify the missing item and keep the disposition pending |

The MVP uses a **0.5 mm sample threshold**. A real threshold comes from the released requirements. The Creo worker, production rules for missing evidence, and sign-off workflow are proposed integrations.

## Connect to real engineering systems later

For the full proposed deployment, see the [production infrastructure and AI agent architecture](docs/production-architecture.md). It covers Azure hosting, Blob Storage or Amazon S3, PostgreSQL, the Creo job queue, identity, monitoring, and engineer sign-off.

Replace the synthetic lookup with a read-only PLM integration that preserves revision and project permissions. Replace the 2D comparison with jobs on an approved, licensed Creo worker. Keep the same change, part, and workflow identifiers in the MCP results, and attach the actual CAD report for engineering sign-off. The demo contains only synthetic data.
