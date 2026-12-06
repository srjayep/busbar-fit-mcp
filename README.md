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

### 0. Install the Mac prerequisites

Open **Terminal** from Applications → Utilities. This guide uses Python 3.12, the version used in the project's automated tests.

| Component | What it is for |
|---|---|
| Apple Command Line Tools | Provides Git to clone and update the repository |
| Homebrew | Installs the command-line tools used in this guide |
| Python 3.12 | Runs the demo and provides `venv` for the MCP server |
| GitHub CLI and repository access | Signs in and clones the private repository |
| Codex CLI and a ChatGPT sign-in with Codex access | Runs the interactive AI demo in step 3 |
| Python MCP SDK | Installed into the project virtual environment from `requirements.txt` in step 3 |

**Install Git.** Check for Apple's Command Line Tools with `xcode-select -p`. If they are missing, run the command below and complete the macOS installer. Then run `git --version`.

```bash
xcode-select --install
```

**Install Homebrew and the project tools.** If `brew --version` fails, follow the [official Homebrew installer](https://brew.sh/) and run the **Next steps** commands it prints to add Homebrew to your shell. Homebrew uses different default paths on Apple Silicon and Intel Macs. Open a new Terminal if needed and confirm `brew --version` works.

```bash
brew install python@3.12 gh
python3.12 --version
gh --version
```

**Install Codex for the AI demo.** Use the following commands for step 3. For the terminal-only fit check, continue directly to step 1.

```bash
brew install --cask codex
codex --version
```

If Homebrew is unavailable on your Mac, use the [Python macOS installer](https://www.python.org/downloads/macos/), the [GitHub CLI installation guide](https://cli.github.com/), and the [Codex CLI guide](https://developers.openai.com/codex/cli/). With a newer Python installer, use its versioned Python command in place of `python3.12` below.

### 1. Clone the private repository

Open Terminal and sign in as `srjayep`. When prompted, choose **GitHub.com**, **HTTPS**, and **Login with a web browser**.

```bash
gh auth login
gh auth status
gh repo clone srjayep/busbar-fit-mcp
cd busbar-fit-mcp
```

If you already cloned the repository, open Terminal in your existing `busbar-fit-mcp` folder and run `git pull --ff-only` to get the latest files.

### 2. Run the 5 mm example

```bash
python3.12 demo.py
```

In the JSON output, look for `before.signed_edge_clearance_mm: 4.0` and `after.signed_edge_clearance_mm: -1.0`. The status changes from `fits_section` to `interference`. The negative number means the parts overlap by 1 mm in the simulated cross-section.

The local calculation uses only Python's standard library. It runs without cloud services, AI API keys, or a Creo license.

| Sample | Busbar | Change | Expected result |
|---|---|---|---|
| CR-4172 | BB-218 Rev D | Slot moves up 5 mm | 4 mm clearance before, 1 mm overlap after |
| CR-4173 | BB-218 Rev D | Slot moves up 1 mm | 4 mm clearance before, 3 mm clearance after |

Run the second case with `python3.12 demo.py CR-4173 BB-218`.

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

To see how the demo handles an unknown request, run `python3.12 demo.py UNKNOWN BB-218`. The CLI reports that the change is unknown and exits with an error.

### 3. Connect the MCP server to Codex

Run these commands from inside the project folder. They install the MCP dependency in a local virtual environment, run the tests, and register the server with Codex.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
codex mcp add busbar-fit -- "$PWD/.venv/bin/python" "$PWD/fit_server.py"
codex mcp list
```

Confirm `busbar-fit` appears in the list. This setup registers the server for future Codex sessions, so you can skip it if the server is already registered.

### 4. Invoke the AI agent in Codex

`python3.12 demo.py` runs the Python calculation directly. To see the AI agent choose a tool and explain the result, start a **new Codex session** from the project directory:

```bash
codex
```

If prompted, sign in with a ChatGPT account that has Codex access. At the **Codex prompt**, paste:

> Use the busbar-fit MCP tools to check whether busbar BB-218 still fits after change CR-4172. Look up the change and released part, call `compare_busbar_fit`, and report the before-and-after rack revisions, signed clearances, and fit statuses. List the tools you actually called and label the result as a simulated 2D fit check.

**Verify it ran through the agent.** In Codex's tool activity, look for a call to `compare_busbar_fit` on the `busbar-fit` server with `CR-4172` and `BB-218`. The expected result is **4 mm clearance in rack Rev B** and **−1 mm signed clearance in rack Rev C**, meaning 1 mm of overlap. The tool activity shows that Codex called the server.

Try a second prompt with `CR-4173` and the same busbar. The tool should report **3 mm clearance after the change**. This uses a different fixture and gives the agent a different result to explain.

If you see no MCP call, exit Codex, run `codex mcp list` in Terminal, and start a new session after confirming `busbar-fit` appears. If the server is listed but still fails to launch, check the paths with `codex mcp get busbar-fit` and rerun the MCP test from step 3.

#### What Codex gets from MCP

| Tool call | What the demo returns |
|---|---|
| `get_change_request(change_id="CR-4172")` | The 5 mm bracket change, before rack Rev B, and after rack Rev C |
| `get_released_part(part_number="BB-218")` | Busbar Rev D, its 2 mm mating edge, and its fixed centerline |
| `get_fit_workflow()` | The 2D cross-section method and the 0.5 mm minimum clearance |
| `compare_busbar_fit(change_id="CR-4172", part_number="BB-218")` | The calculated clearance and status for both rack revisions |

The report Codex writes should read roughly like this:

> **Simulated result for CR-4172.** Busbar BB-218 Rev D fits rack Rev B with 4 mm of clearance. In rack Rev C, the slot has moved 5 mm and the copper edge overlaps the housing by 1 mm. This is a 2D fixture result. Engineering verification is required before deciding whether to reuse the part.

### Setup troubleshooting

| Symptom | What to check |
|---|---|
| `brew` or `python3.12` is missing | Follow Homebrew's shell setup, open a new Terminal, and verify `brew list --versions python@3.12`. |
| GitHub says the repository cannot be found | Run `gh auth status` and confirm the signed-in account can open the private repository. |
| `demo.py` or `requirements.txt` cannot be found | Run `pwd` and `ls` to confirm you are in the cloned `busbar-fit-mcp` folder. |
| MCP fails to start after cloning again or moving the folder | Run the tests again and check `codex mcp get busbar-fit`. If it points to the old folder, remove that entry with `codex mcp remove busbar-fit` and repeat the registration command from the current folder. |

The local MVP uses synthetic JSON fixtures and the Python MCP server. **Azure, AWS/S3, PostgreSQL, Docker, and a Creo license are only relevant to a production integration.**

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

### Worked example: CR-4172 from rule result to engineer decision

Look for these values in `compare_busbar_fit`, whether you run the local demo or ask Codex to call the tool.

| Rack revision | Signed clearance | Rule output |
|---|---:|---|
| Rev B, original | +4.0 mm | `fits_section` |
| Rev C, connector shifted across the opening by 5 mm | −1.0 mm | `interference` |

The rule compares clearance with zero and the 0.5 mm sample minimum. A negative value means overlap. A value from zero up to the minimum means insufficient clearance. A value at or above the minimum passes the simulated section check.

**What Codex reports:** “BB-218 Rev D has 4 mm of clearance in rack Rev B. In rack Rev C the simulated fit check reports 1 mm of overlap. Engineering disposition is pending.” Codex reads the tool output and explains the evidence.

**Where the engineer acts in the proposed production workflow:**

1. **Before the check:** If two part revisions match or a mounting reference is missing, confirm the exact assemblies and alignment before the Creo job runs.
2. **After the check:** Review the part revisions and Creo evidence, confirm whether connector movement or an insertion-path check affects the result, then record **reuse**, **redesign**, or **more testing**.

The local demo returns the rule result immediately. It has no interactive approval screen or persisted engineer decision. Those belong to the proposed Creo-backed workflow.

## Connect to real engineering systems later

For the full proposed deployment, see the [production infrastructure and AI agent architecture](docs/production-architecture.md). It covers Azure hosting, Blob Storage or Amazon S3, PostgreSQL, the Creo job queue, identity, monitoring, and engineer sign-off.

Replace the synthetic lookup with a read-only PLM integration that preserves revision and project permissions. Replace the 2D comparison with jobs on an approved, licensed Creo worker. Keep the same change, part, and workflow identifiers in the MCP results, and attach the actual CAD report for engineering sign-off. The demo contains only synthetic data.
