# Busbar Fit MCP

**Can a 5 mm design change put Friday’s shipment at risk?**

A rack maker moves a connector bracket to make room for cooling hardware. Its supplier has already taken the order for the copper busbars. Can the supplier still ship those parts for Friday’s build?

In this fictional demo, the original design leaves **4 mm of clearance**. After the bracket moves, the parts **overlap by 1 mm**. That puts Friday’s build at risk and gives both teams a clear next step.

- **Engineering and Quality** review whether the bracket or busbar can be adjusted and approve a configuration that fits.
- **Supply Chain** checks whether approved parts are in stock or can arrive in time for the build.

Busbar Fit MCP shows how an AI assistant can bring the fit result and shipment risk into one review. Engineering and Quality make the approval decision.

[See the AI agent demo](#run-the-ai-agent) · [Explore the visual demo](#run-the-local-website)

[See the agent architecture and walkthrough](#agentic-shipment-review) · [Set up the review workspace](docs/shipment-review.md) · [Read the changelog](CHANGELOG.md)

## How it works

The AI agent identifies the affected part and rack revisions and calls the fit-check tool through MCP. The tool calculates clearance using fixed engineering rules. The workflow then shows how the result informs a supply chain review.

<a name="agentic-shipment-review"></a>
<details>
<summary><strong>Agent architecture</strong></summary>

![Busbar Fit MCP architecture showing case intake, agent controls, cited evidence, storage, and model inference](docs/images/busbar-fit-mcp-architecture.png)

The review gives Engineering, Quality, and Supply Chain one case to work from. It brings the fit result, cited evidence, material availability, and engineering decision together before a shipment decision.

### What each feature changes for the team

| Feature | Business benefit |
| --- | --- |
| **Two model roles** | A configured larger model selects the next eligible tool. A smaller model turns notes into proposed fields, such as build demand, for a person to confirm before they become case inputs. |
| **Saved workflow and checkpoints** | Teams can pause for missing information or engineering review and return to the same case later. |
| **Retries and scope changes** | A failed tool can be retried while completed work is kept. A change to the part or change request clears evidence tied to the old scope. |
| **Cited document search** | Reviewers can compare conflicting statements and see the document and revision behind each one. The fit calculation uses the released demo geometry. |
| **Case memory through MCP** | An MCP client can retrieve a compact summary of the saved case, with recent actions and cited excerpts. |
| **Audit trail and approval controls** | Reviewers can see tool outcomes and the recorded decision. A failed fit blocks approval. Automated tests cover failure recovery, conflicting evidence, and approval controls. |

### What the large model, small model, and RAG do

| Component | Main job | Busbar example |
| --- | --- | --- |
| **Large language model** | Chooses the next eligible tool. | It can run the fit check, then check whether eligible stock and inbound parts cover Friday’s build. |
| **Small language model** | Extracts specific details from notes for a person to confirm. | From “We need 30 busbars for Friday’s build,” it proposes **30 units** as demand. The planner confirms the quantity before it becomes a case input. |
| **RAG (retrieval-augmented generation)** | Finds relevant documents and gives the agent cited excerpts. | It surfaces the released drawing showing a **5 mm** move and the supplier note saying **4 mm**, so Engineering can verify which source applies. |

The fit calculator uses the released demo dimensions to calculate **1 mm of interference**. Engineering and Quality use the result to review the configuration and record an approval or hold.

### Walkthrough from busbar fit to shipment review

1. **Busbar fit.** Open change `CR-4172` for busbar `BB-218`. The drawing shows a **5 mm** bracket move, while an unverified supplier note says **4 mm**. The agent shows both citations. The fit tool uses the released demo geometry and calculates **4 mm of clearance before the change and 1 mm of interference after it**. That interference blocks approval of the current configuration.
2. **Quality and engineering review.** Review the drawing and fit result, then record a hold. To test an alternate configuration, switch to `CR-4173`. Its **1 mm** bracket move leaves **3 mm of clearance**. The workspace clears the old fit, supply evidence, and decision when the scope changes, so the reviewer can assess and approve the revised fit on its own evidence.
3. **Supply Chain and shipment review.** Reconfirm stock and inbound quantities for the revised configuration. For Friday's build, **20 eligible units in stock + 10 confirmed inbound arriving by the required date = 30 units**, covering demand of **30**. Missing supply evidence pauses the case. With a passing fit, recorded engineering approval, and enough eligible material, the workspace marks the case **eligible for shipment review**. The team makes the release decision.

This is the decision sequence. The agent can gather supply and fit evidence in either order, with fit and human approval gating the recommendation.

[Run the complete example](docs/shipment-review.md)

</details>

<a name="engineering-to-supply-chain-workflow"></a>
<details>
<summary><strong>Engineering-to-supply-chain workflow</strong></summary>

```mermaid
flowchart TD
    A["1. Summit requests a fit check for the bracket change"]
    B["2. Customer Engineering · Intake and Traceability Agent"]
    C["3. Product Engineering · Engineering Validation Agent"]
    D{"4. Design Engineering and Quality review the options"}
    E["5. Supply Chain · Supply Chain Impact Agent"]
    F["6. Copperline reports findings and delivery risk to Summit"]

    A --> B --> C --> D
    D -->|Check revised bracket or busbar| C
    D -->|Record the disposition| E --> F
```

| Department | What happens |
| --- | --- |
| **Customer Engineering** | The Intake and Traceability Agent identifies change `CR-4172`, busbar `BB-218 Rev D`, and the rack revisions to compare. |
| **Product Engineering** | The Engineering Validation Agent calls the MCP fit-check tool and explains where the housing overlaps the busbar. |
| **Design Engineering and Quality** | Summit evaluates a bracket adjustment. Copperline evaluates whether the busbar can be reused or reworked. Engineering and Quality approve the configuration and record what can be used, reworked, or held. |
| **Supply Chain** | The Supply Chain Impact Agent identifies the stock, open purchase orders, supplier commitments, and build cutoff that Procurement and Planning need to verify. Copperline uses that evidence to respond to Summit. |

The agent roles describe the workflow. Codex handles the fit-check conversation in this walkthrough. The separate [supplier deviation demo](#supplier-deviation-and-delivery-impact-demo) uses sample lot, inspection, and delivery records to demonstrate the three stages. Live purchase order and inventory integration is a production extension.

The same handoff applies between plants. A rack assembly plant provides the revised design and build date, the components plant confirms what it has made, and Planning checks approved stock and incoming plant transfers.

</details>

### Illustrative rack hardware

![AI-generated illustration of a rack power connector and a 48 V busbar with arrows marking the mating areas](docs/images/rack-connector-mating-points.webp)

The arrows point to the connector contacts and exposed copper busbar blades. As the server slides into the rack, the connector contacts mate with the blades. The fit simulation uses separate demo geometry.

### Rack hardware and fit slider

![Animated GPU rack showing the fixed busbar, the connector bracket moving up 5 mm, and the DesignVault and CADeo workflow](docs/images/rack-cooling-busbar-fit.gif)

In this illustrative cooling change, the **connector bracket moves up 5 mm** while the **copper busbar stays fixed**. The cross-section shows **4 mm of clearance** before the move, contact at 4 mm of lift, and **1 mm of interference** after the full move. The whole-rack view exaggerates the motion for visibility.

1. **DesignVault PLM** identifies the drawing, assembly, and part revisions to check.
2. **The AI agent and CADeo** would run the fit check on those revisions in an integrated workflow. The local demo calculates the result using its own geometry.
3. **Engineering and Quality** can review the result linked to the DesignVault change record before deciding whether to release the revised design.

On the local demo website, choose **Explore the rack hardware and fit slider**.
Use the hardware illustration to identify the connector and busbar, then move
the simulated housing while the copper busbar stays fixed.

| Connector lift | Simulated result |
| --- | --- |
| 0 mm | 4 mm clearance |
| 4 mm | Edges touch |
| 5 mm | 1 mm overlap |

Return to the main demo and run **CR-4172** to see the 5 mm change reported
through MCP. Select **View 3Dverse 3D model** to inspect both revisions in
3D. The slider uses the demo dimensions. A production fit check requires the
released assembly geometry and tolerances.

<a name="complete-the-following-setup-steps-before-running-the-project-on-your-macbook"></a>
<details>
<summary><strong>Complete the following setup steps before running the project on your MacBook.</strong></summary>

If Git is missing, run `xcode-select --install`. Install [Homebrew](https://brew.sh/) if needed, then open Terminal:

```bash
brew install python@3.12 gh
gh auth login
gh repo clone srjayep/busbar-fit-mcp
cd busbar-fit-mcp
```

Sign in to GitHub with an account that has access to the private repo. If you already cloned it, open the project folder and run `git pull --ff-only`.

Create the virtual environment and install the project dependencies once:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### Repository layout

| Path | Responsibility |
| --- | --- |
| `busbar_mcp/agents/` | Runs the intake, engineering review, and supply chain impact stages. |
| `busbar_mcp/mcp/` | Exposes engineering and supplier tools to MCP clients. |
| `busbar_mcp/engineering/` | Calculates clearance and interference using deterministic rules. |
| `busbar_mcp/supply_chain/` | Traces supplier lots and assesses delivery impact after disposition. |
| `busbar_mcp/integrations/` | Connects to DesignVault and exports or opens OpenUSD scenes. |
| `busbar_mcp/web/` and `busbar_mcp/cli/` | Serve the browser demo and provide command-line entry points. |
| `fixtures/` and `tests/` | Hold synthetic cases, sample decisions, and automated checks. |

The root-level demo scripts forward to the package, so the commands below still work.
You can also launch the MCP server with `python -m busbar_mcp.mcp.server`.

</details>

<a name="run-the-ai-agent"></a>
<details>
<summary><strong>Run the AI agent</strong></summary>

From the project folder, install Codex if needed and register the MCP server once:

```bash
brew install --cask codex
codex mcp add busbar-fit -- "$PWD/.venv/bin/python" "$PWD/fit_server.py"
codex mcp list
codex
```

Sign in to Codex if prompted. Enter Summit’s request at the **Codex prompt**:

> We moved the connector bracket up 5 mm. Can you still ship the busbars for Friday’s build?

For a repeatable run, include change `CR-4172` and busbar `BB-218`. Look for `compare_busbar_fit` in Codex’s tool activity. The tool calculates fit, and the agent explains the evidence.

1. **Design review.** Ask, “we moved the connect bracket up 5mm. can you still ship the busbars for friday build?”
2. **Design review.** Ask, "Can you provide more details?"
3. **Design change.** Ask, “Provide impact analysis”
4. **Supply chain risk.** Ask, “Give details of supply chain risk, stock and purchase order details”

**Copperline’s response to Summit:** “The simulated Rev C fit check found **1 mm of interference** with the existing busbar. Engineering needs to approve a compatible configuration. Friday’s shipment remains unconfirmed until we verify eligible stock, incoming orders, and the build cutoff.”

**Try another case:** Ask AI agent to check `CR-4173`, or run `python3.12 demo.py CR-4173 BB-218`. The 1 mm shift leaves 3 mm of clearance.

### AI agent run evidence

**Friday shipment question and engineering change fit-check details**

The simulated fit goes from **4 mm clearance** to **1 mm interference** after the 5 mm bracket move.

![Codex compares rack revisions B and C for BB-218, showing 4 mm clearance before the move and 1 mm interference after](docs/images/codex-friday-shipment-light.webp)

**Follow-up impact analysis**

AI agent explains the **assembly, inventory, and shipment implications** and flags what Engineering must verify before release.

![Codex summarizes the simulated assembly, inventory, shipment, and engineering release implications for CR-4172](docs/images/codex-impact-analysis-light.webp)

**Supply chain risk and purchase order details**

AI agent identifies the stock balances, open purchase order lines, supplier commitments, and build demand needed to quantify Friday’s risk. Actual stock and purchase order quantities are unverified in this run.

![AI agent identifies supply chain risk, missing stock and purchase order details, and recovery options for the Friday Rev C build](docs/images/codex-supply-chain-risk-light.webp)

</details>

<a name="run-the-local-website"></a>
<details>
<summary><strong>Run the local website</strong></summary>

From the `busbar-fit-mcp` folder, launch the website using the MacBook setup above.

```bash
.venv/bin/python web_demo.py --open
```

For later sessions, run `.venv/bin/python web_demo.py --open` from the project folder. Keep that Terminal session running while you use the site. If the browser tab doesn’t open, visit [the local demo](http://127.0.0.1:8000) on the same Mac.

Use the same request from Summit. Copperline walks through the evidence with the browser controls.

| Step | What to show |
| --- | --- |
| **1. Customer request** | Select **CR-4172** and click **Run engineering change fit check**. |
| **2. Design review** | Select **View 3Dverse 3D model** to compare Rev B’s 4 mm clearance with Rev C’s 1 mm overlap. **Copy JSON** shows the raw MCP result. |
| **3. Design change** | Open the rack hardware and fit slider to see how a bracket position affects clearance. Engineering would validate and approve any revised production design. |
| **4. Supply chain risk** | Open **Explore supplier traceability and delivery impact**. In this separate supplier case, Copperline traces busbar lot `BB-218-L17` to 12 Rev B racks using connector `CON-350`. Run intake and click **Apply sample disposition** to see the five deliveries at risk. |
| **5. Report back to Summit** | Use the fit result and sample delivery assessment to explain what was verified, what requires engineering approval, and what needs supplier confirmation before promising a ship date. |

The website buttons run the demo tools through MCP. The Codex walkthrough shows the agent interpreting the request and choosing tools.

[![Busbar fit check and supplier lot traceability through engineering review and delivery impact](docs/images/busbar-demo-continuation.webp)](docs/images/busbar-demo-continuation.webp)

Press **Control+C** in Terminal to stop the website.

### DesignVault and 3Dverse demo

Run `.venv/bin/python integration_demo.py --scene busbar-fit.usda` to print the comparison
and export both revisions in one OpenUSD scene. The default case uses simulated
DesignVault evidence and the same local fit calculation as the web demo. The
model uses simplified cross-sections in millimeters. An engineer reviews the
result before any release.

The web demo offers **Download 3Dverse scene** after a engineering change fit check. MCP clients
can call `export_busbar_fit_scene` for the report and USDA scene text.

Open the exported file in an OpenUSD-compatible viewer. For a Kit-based
viewer, make the project importable and run this in its Script Editor:

```python
import asyncio
from busbar_mcp.integrations.scene_viewer import open_demo

asyncio.ensure_future(open_demo("/absolute/path/to/busbar-fit.usda"))
```

After running a fit check in the website, select **View 3Dverse 3D model**.
Rotate the before and after models together and review the edge clearance or
overlap, connector offset, busbar height, slot height and clearance requirement.
The browser renders the same simulated geometry used by the OpenUSD download.

#### Live DesignVault document search

Set `DESIGNVAULT_MCP_URL` to your document search service's HTTPS MCP endpoint.
Supply the full authorization header value through `DESIGNVAULT_AUTHORIZATION`.
Set `DESIGNVAULT_XSRF_TOKEN` if your endpoint requires it. The connector discovers a single advertised tool named `search_documents` or
ending in `_search_documents`. Set `DESIGNVAULT_SEARCH_TOOL` to choose a tool
explicitly and `DESIGNVAULT_QUERY_FIELD` if its search argument differs from `query`.

Run `.venv/bin/python integration_demo.py --live-designvault --scene busbar-fit.usda`.
Live search adds authorized document evidence to the report. The fit calculation
uses synthetic geometry, and the exported scene uses OpenUSD.

**Demo labels:** CADeo refers to the proposed CAD validation tool, DesignVault
to the engineering document search, and 3Dverse to the browser visualization
and OpenUSD export.

</details>

<a name="run-the-engineering-change-fit-check-in-terminal"></a>
<details>
<summary><strong>Run the engineering change fit check in Terminal</strong></summary>

```bash
.venv/bin/python demo.py
```

</details>

<a name="rules-and-engineer-review"></a>
<details>
<summary><strong>Rules and engineer review</strong></summary>

The demo rule flags **negative clearance** as interference, **0 to less than 0.5 mm** as insufficient clearance, and **0.5 mm or more** as a pass for this simulated section.

In the proposed CADeo workflow, an engineer resolves missing or ambiguous assembly inputs before the check. Afterward, they review the CAD evidence and decide **reuse, redesign, or more testing**. The local demo uses sample data and has no approval screen.

See the [production architecture](docs/production-architecture.md) for the AI agent, Azure, MCP, CADeo, PostgreSQL, Blob Storage or S3, and sign-off. The Mac demo runs without those cloud services or a CADeo license.

</details>

<a name="troubleshooting-and-tests"></a>
<details>
<summary><strong>Troubleshooting and tests</strong></summary>

- **The MCP server is running and there’s no website.** Codex uses `fit_server.py` for tool calls in its own interface. Launch the browser interface separately with `.venv/bin/python web_demo.py --open`. The website starts `fit_server.py` when you run a fit check.
- **Port 8000 is occupied.** Run `.venv/bin/python web_demo.py --open --port 8001`. The server prints the address to open in your browser.
- If Codex cannot find the tool, run `codex mcp list`, verify `busbar-fit` is listed, and start a new Codex session. If you moved the repo, remove the old registration with `codex mcp remove busbar-fit` and register it again from the new folder.
- After installing the MCP dependency, run `.venv/bin/python -m unittest discover -s tests -v` to test the fit rules and MCP connection.

</details>

<a name="supplier-deviation-and-delivery-impact-demo"></a>
<details>
<summary><strong>Supplier deviation and delivery impact demo</strong></summary>

In synthetic case `DEV-017`, a supplier uses an alternate forming fixture on
`BB-218` Rev D busbars from lot `BB-218-L17`. The fixture may shift the mating
edge that slides into demo connector `CON-350`. The affected lot is traced to
12 Rev B racks, and engineering and quality review the simulated inspection
results before assessing delivery impact.

This scenario starts with a supplier process deviation. The separate fit check
for `CR-4172` starts with a customer bracket change on rack Rev C.

On the local website, choose **Explore supplier traceability and delivery impact**.
Click **Run intake and traceability** to review the supplier notice, affected
serial numbers, and inspection evidence. Then click **Apply sample disposition**
to see delivery risk by serial number. The browser demo uses the same offline
MCP stages as the CLI.

Run the intake and engineering stages through the local MCP server:

```bash
.venv/bin/python supplier_deviation_demo.py
```

The report stops at `awaiting_engineering_and_quality_disposition`. To walk
through the complete example, explicitly pass the recorded **sample** decision:

```bash
.venv/bin/python supplier_deviation_demo.py --disposition fixtures/sample_disposition.json
```

The three stages trace affected serials, collect engineering evidence, and
evaluate delivery impact. The sample clears **5** for delivery review, sends **4**
to rework, and holds **3** pending inspection. Two rework estimates fall within
the planned delivery date and still require reinspection. Two fall after it.

Both commands run offline with deterministic MCP tools. For model-assisted
summaries, install the optional `openai` Python package, set
`OPENAI_API_KEY`, and add `--model YOUR_RESPONSES_MODEL_ID`. Each role-specific
agent calls its scoped tool and summarizes the returned synthetic evidence.
The Python runner binds the case and checks the disposition before calculating
impact. The model summaries never become approval inputs.
The sample reviewer names are demo inputs. A production system would retrieve
approved dispositions from an authenticated quality workflow.

</details>

<a name="synthetic-engineering-changes-and-agent-evaluation"></a>
<details>
<summary><strong>Synthetic engineering changes and agent evaluation</strong></summary>

<img src="docs/images/synthetic-dataset-workflow.svg" alt="Proposed workflow from synthetic dataset generation through Busbar Fit MCP agent evaluation and human engineering review" width="100%">

The diagram shows the proposed workflow. The repository includes 1,000 scenarios.

The [eight-case preview](evaluation/data/preview.jsonl) and [1,000-scenario dataset](evaluation/data/scenarios.jsonl.gz)
cover passing fits, interference, clearance below the minimum, missing inputs, and engineering approval.
Each row includes rack and connector identifiers, the busbar revision, bracket movement, fit results,
inventory and open orders, the build date, shipment risk, and a customer request.

The generator uses the same deterministic cross-section function as the demo. Shipment labels use
a synthetic policy: only purchase orders scheduled to arrive by the build date count toward coverage.
A passing fit can still require engineering approval or have insufficient material.

### Generate cases locally

From the repository root after the MacBook setup:

```bash
.venv/bin/python -m evaluation.generate --count 8 --output /tmp/busbar-preview.jsonl
.venv/bin/python -m evaluation.generate --count 1000 --seed 4172 --output /tmp/busbar-scenarios.jsonl
```

### Optionally use NVIDIA Data Designer

Use a separate virtual environment for Data Designer. Its local samplers vary the nominal clearance
input and customer request style. The project derives the actual before-and-after clearance and status
from the engineering calculation. These sampler commands need no model API key.

```bash
python3.12 -m venv /tmp/busbar-data-designer
/tmp/busbar-data-designer/bin/python -m pip install data-designer==1.1.0
/tmp/busbar-data-designer/bin/data-designer validate evaluation/data_designer_config.py
/tmp/busbar-data-designer/bin/data-designer preview evaluation/data_designer_config.py -n 8 --non-interactive
/tmp/busbar-data-designer/bin/data-designer create evaluation/data_designer_config.py -n 1000 \
  --dataset-name scenario_inputs --artifact-path /tmp/busbar-designer --output-format jsonl --no-tui
.venv/bin/python -m evaluation.generate --count 1000 --seed 4172 \
  --designer-samples /tmp/busbar-designer/scenario_inputs/scenario_inputs.jsonl \
  --output /tmp/busbar-scenarios.jsonl
```

Keep the exported sampler rows if you want to reproduce a Data Designer run. The committed dataset
was generated using those samplers.

### Evaluate the AI agent

Install and sign in to Codex as described in [Run the AI agent](#run-the-ai-agent), then run:

```bash
.venv/bin/python -m evaluation.evaluate evaluation/data/preview.jsonl \
  --limit 8 --output /tmp/busbar-evaluation-results.jsonl
```

The runner starts a fresh Codex session for each case and supplies a separate MCP server with that
case's synthetic evidence. It checks whether Codex called both the fit and supply tools and reported
the expected clearances, fit status, shipment risk, and approval requirement. Results are written
per case as JSONL, with a pass count and per-field counts printed in Terminal. A failed case or
runtime error returns a nonzero exit status. Use a small limit before running the full corpus because
each scenario invokes Codex separately.

</details>

<a name="upcoming-features---future-roadmapreleases"></a>
<details>
<summary><strong>Upcoming features - Future Roadmap/Releases</strong></summary>

The roadmap proposes a multimodal agent that can review customer emails, CAD drawings, and part photos together. It would use Busbar Fit MCP to bring engineering and supply chain evidence into one review, with agent evaluation and human engineering approval before a business decision.

The diagram shows candidate integrations for future development.

<img src="docs/images/upcoming-features.svg" alt="Proposed workflow from customer emails, CAD drawings, and part photos through Busbar Fit MCP, agent evaluation, and human engineering approval" width="100%">

### Development and production environments

The proposed setup uses local AI models for development and cloud AI/GPU for production workloads.

<img src="docs/images/development-production-roadmap.svg" alt="Bus Bar Fit project roadmap with local AI models for development and cloud AI/GPU for production workloads" width="100%">

</details>

<a name="license"></a>
<details>
<summary><strong>License</strong></summary>

The original Busbar Fit MCP source code is licensed under the [Apache License, Version 2.0](LICENSE). Third-party dependencies, images, drawings, and other materials remain subject to their respective licenses or terms.

</details>

<a name="contributing"></a>
<details>
<summary><strong>Contributing</strong></summary>

Pull requests are welcome to help turn this project into a **multimodal agent**.
One starting point is to let the agent read an annotated engineering drawing
or screenshot, identify the proposed change, and ask an engineer to confirm
the extracted details before running the fit check.

</details>
