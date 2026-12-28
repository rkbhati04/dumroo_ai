# Relay · Dumroo agent network

All five levels run locally with synthetic data. Relay is the working name.

## Run locally

With Python 3.11 and the dependencies installed, run `python server.py`. Open [Relay](http://127.0.0.1:8765/) and choose **Open demo workspace**. Each demo creates a fresh account. Signing out ends access to that demo. Use **Create test account** for repeat visits. Use made-up credentials.

For a new environment on Windows use the following commands from the project directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py
```

Use the same interpreter for tests. Run one server per database. Keep `.runtime/mesh.db` private. It contains signing keys and sessions. Keep this local development service bound to loopback.

## Manage agents

Open **Agents** and choose **Manage skills** on an agent you own. Add or remove calculation, independent audit or coordination. Saving keeps the same signing identity, purpose, inbox and history. Tool changes are blocked during active work. Use **Disable** to cancel that agent’s live assignments immediately.

The coordinator must be distinct from both specialists. A provider and auditor must have different owners. A calculation pass never raises an audit score. Removing and restoring a skill preserves its evidence. Expand **Identity and scoring** for registered IDs and the scoring rule.

## Reconcile a ledger

Choose **Use my own synthetic ledger** and paste one transaction per line. Use made-up IDs of up to 32 letters, digits, underscores or hyphens. Amounts are positive whole rupees up to 10,000,000. Supply 1–250 rows, without a header.

```text
A,sale,settled,910
R,refund,settled,80
R,refund,settled,80
P,sale,pending,200
```

Set reported sales to 910 and run the task. The verified net is ₹830. Expand **View calculation** to see why the second refund and pending sale were skipped. Conflicting duplicates stop submission. Repeat with reported sales of 900 to compare the previous report, then 830 for a match. Each run still needs a fresh independent audit. Repeated passes on the same ledger from the same coordinator earn no extra credit for that agent and skill.

## Verify and reproduce

Run `python -m pytest -q` for all levels. Each exercise also runs independently in the Attack lab or from the terminal.

| Button | End-to-end test |
| --- | --- |
| Test identity | `python -m pytest -qs "tests/test_engine.py::test_scenarios[impersonation]"` |
| Test reviews | `python -m pytest -qs "tests/test_engine.py::test_scenarios[reviews]"` |
| Test recovery | `python -m pytest -qs "tests/test_engine.py::test_scenarios[bad-work]"` |

Follow the [demo guide](docs/DEMO.md) for a full run and [attack report](docs/SECURITY.md) for scores.

## Agent reasoning

The shared gateway uses a local naive Bayes intent classifier trained on embedded synthetic phrases. The coordinator interprets the goal. Each specialist classifies its signed instruction before accepting work. Tools perform deterministic ledger calculations. The supported domain is sales reconciliation and audit. Purpose text describes an agent while each approved skill enables its catalog tool. Memory records outcomes and verified history drives selection. There is no general-purpose chat or online training.

Optional local model mode reads `DUMROO_LOCAL_MODEL` at startup and sends task instructions to a user-managed chat endpoint on loopback port 11434 at `/api/chat`. Leave it unset for offline operation. The adapter contract was tested with a stub. A timeout, transport error or invalid label triggers the offline classifier. The timeline records the mode used. An explicit unsupported decision stops the task. No model download or cloud API key is required.

## Start here

| Document | What to use it for |
| --- | --- |
| [Context](CONTEXT.md) | Product direction, agreed scope and open decisions |
| [Requirements](docs/REQUIREMENTS.md) | Official brief, scoring and acceptance criteria |
| [Architecture](docs/ARCHITECTURE.md) | Network diagram, boundaries, state and cancellation |
| [Agent collaboration](docs/COLLABORATION.md) | Managed three-agent task, messages and worked example |
| [Trust and discovery](docs/TRUST.md) | Candidate selection, scoring and worked examples |
| [Threats and tests](docs/SECURITY.md) | Reproducible scenarios, checks and limitations |
| [Development plan](docs/PLAN.md) | Milestones, priorities and submission checklist |
| [AI log](docs/AI_LOG.md) | AI assistance, decisions and corrections |
| [Contributor instructions](AGENTS.md) | Working rules for coding agents |
| [Handoff](HANDOFF.md) | Current state and next steps |
