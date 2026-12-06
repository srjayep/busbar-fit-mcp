# Busbar Fit MCP

Can the existing busbar still fit after a customer moves the connector by 5 mm? This Mac demo runs a simulated 2D fit check. Run it directly in Terminal or ask Codex to call it through MCP.

## 1. Set up your Mac

If Git is missing, run `xcode-select --install`. Install [Homebrew](https://brew.sh/) if needed, then open Terminal:

```bash
brew install python@3.12 gh
gh auth login
gh repo clone srjayep/busbar-fit-mcp
cd busbar-fit-mcp
```

Sign in to GitHub with an account that has access to the private repo. If you already cloned it, open the project folder and run `git pull --ff-only`.

## 2. Run the fit demo

```bash
python3.12 demo.py
```

| Rack revision | Result |
|---|---|
| Rev B, original | **4 mm clearance** |
| Rev C, connector shifted 5 mm | **1 mm overlap**. The output shows `-1.0` mm and `interference`. |

![ORv3 busbar and connector product images above the simulated 5 mm shift](docs/images/busbar-fit-5mm.png)

Hardware references: [Molex ORv3 busbar](https://www.molex.com/en-us/industries-applications/power-for-data-center) and [TE ORv3 connector](https://www.opencompute.org/products/653/te-connectivity-it-gear-input-connector). The shift is across the mating opening. The measurements are synthetic.

## 3. Run the same check with the AI agent

From the project folder, install Codex if needed and register the MCP server once:

```bash
brew install --cask codex
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
codex mcp add busbar-fit -- "$PWD/.venv/bin/python" "$PWD/fit_server.py"
codex mcp list
codex
```

Sign in to Codex if prompted. At the **Codex prompt**, enter:

> Use the busbar-fit MCP tools to look up change CR-4172 and busbar BB-218. Call `compare_busbar_fit` and report the before-and-after clearances and fit statuses.

Look for the `compare_busbar_fit` MCP call in Codex's tool activity. Codex chooses the tool and explains its output. The same Python code calculates the result in both demos.

**Try another case:** Ask Codex to check `CR-4173`, or run `python3.12 demo.py CR-4173 BB-218`. The 1 mm shift leaves 3 mm of clearance.

## Rules and engineer review

The demo rule flags **negative clearance** as interference, **0 to less than 0.5 mm** as insufficient clearance, and **0.5 mm or more** as a pass for this simulated section.

In the proposed Creo workflow, an engineer resolves missing or ambiguous assembly inputs before the check. Afterward, they review the CAD evidence and decide **reuse, redesign, or more testing**. The local demo uses sample data and has no approval screen.

See the [production architecture](docs/production-architecture.md) for the AI agent, Azure, MCP, Creo, PostgreSQL, Blob Storage or S3, and sign-off. The Mac demo runs without those cloud services or a Creo license.

## Troubleshooting and tests

- If Codex cannot find the tool, run `codex mcp list`, verify `busbar-fit` is listed, and start a new Codex session. If you moved the repo, remove the old registration with `codex mcp remove busbar-fit` and register it again from the new folder.
- After installing the SDK in step 3, run `.venv/bin/python -m unittest discover -s tests -v` to test the fit rules and MCP connection.
