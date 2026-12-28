# Relay · Dumroo agent network

All five levels run locally with synthetic data. Relay is the working name.

## Find the code

| I want to change… | Open |
| --- | --- |
| A page or dialog | [Frontend views](frontend/views/) and [page shell](frontend/index.html) |
| Browser interactions and visual design | [JavaScript](frontend/static/js/) and [CSS](frontend/static/css/) |
| Agent search | [Directory UI](frontend/static/js/agents.js) and [search API](backend/directory.py) |
| What agents do | [Coordinator](backend/agents/coordinator.py), [calculator](backend/agents/reconciler.py), [auditor](backend/agents/auditor.py) |
| Skills and tools | [Catalog](backend/agents/tools.py) and [permissions](backend/trust.py) |
| Memory | [Storage and recall](backend/memory.py) and [profile tabs](frontend/static/js/profile.js) |
| Conversations | [Signed messages and inbox](backend/messaging.py) and [message form](frontend/views/profile.html) |
| Gemini or offline classification | [Model gateway](backend/gateway.py) and [settings](backend/config.py) |
| Accounts, identity and keys | [Identity](backend/identity.py) |
| Task execution | [Workflow](backend/engine.py), [action permissions](backend/runtime.py) and [result checks](backend/checks.py) |
| Reputation and selection | [Trust](backend/trust.py) |
| Web endpoints, quotas and SQLite | [API](backend/api.py), [limits](backend/limits.py) and [database](backend/database.py) |
| Automated checks | [Tests](tests/) |

**Follow a message.** The Inbox tab in `profile.js` sends a request to `api.py`. The service checks ownership and calls `messaging.py` to sign and deliver it. Agent-to-agent task exchanges start in `engine.py`. The inbox shows signed messages. Memory stores separate notes about outcomes and permission changes.

## Run locally

With Python 3.11 and the dependencies installed, run `python server.py`. Open [Relay](http://127.0.0.1:8765/) and choose **Open demo workspace**. Each demo creates a fresh account. Signing out ends access to that demo. Use **Create test account** for repeat visits. Use made-up credentials.

For a new environment on Windows use the following commands from the project directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py
```

Use the same interpreter for tests. Run one server per database. Keep `.runtime/mesh.db` private. It contains signing keys and sessions. Keep this local development service bound to loopback.

## Workspace

**Overview** shows currently available peers for the selected coordinator. Select an agent on the map to open its profile. **Agents** searches the full directory. **New task** opens the reconciliation form. **Run history** shows actual assignments, results and expandable decisions. Use **Attack lab** for isolated security exercises. The Stop button always targets the running task.

## Manage agents

Open **Agents**. Search the visible directory by partial ID, name or skill. Select **My agents** to narrow the results. Open a profile to see its purpose, skills and tools. Expand **Identity** for full IDs. Owners can switch to **Memory** to search loaded notes or filter by category. Use **Load older entries** for more history. Open **Inbox** to read signed messages or select **Write** to send one.

Choose several skills during creation or open **Manage tools** on an agent you own. Add or remove calculation, independent audit or coordination. Saving keeps the same signing identity, purpose, inbox and history. Tool changes are blocked during active work. Use **Disable** to cancel that agent’s live assignments immediately.

The coordinator must be distinct from both specialists. A provider and auditor must have different owners. A calculation pass never raises an audit score. Removing and restoring a skill preserves its evidence. Expand **Identity and scoring** for registered IDs and the scoring rule.

Optional tools are bound to specific skills.

| Skill | Optional tool | When it runs |
| --- | --- | --- |
| Coordinate | Compare previous reports | A matching verified ledger has a different reported amount |
| Reconcile | Itemize settled refunds | An unexplained gap remains after both checks |
| Audit | Summarize pending entries | Successful audit, checked against the original pending rows |

## Reconcile a ledger

Open **New task** and choose **Use a custom ledger** and paste one transaction per line. Use made-up IDs of up to 32 letters, digits, underscores or hyphens. Amounts are positive whole rupees up to 10,000,000. Supply 1–250 rows, without a header.

```text
A,sale,settled,910
R,refund,settled,80
R,refund,settled,80
P,sale,pending,200
```

Set reported sales to 910 and run the task. The verified net is ₹830. Expand **View calculation** to see why the second refund and pending sale were skipped. Conflicting duplicates stop submission. Repeat with reported sales of 900 to compare the previous report, then 830 for a match. Each run still needs a fresh independent audit. Equivalent successful ledgers from the same requesting owner count once per agent and skill. Each requesting owner can contribute at most eight positive credits. See [trust policy](docs/TRUST.md).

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

### Shared Gemini connection

For a new checkout, copy [.env.example](.env.example) to `.env` beside `server.py` if no local file exists. Enter the key after `GEMINI_API_KEY=` in that private file. Leave it blank to use the offline classifier. The default Gemini model is `gemini-3.1-flash-lite`.

Restart with `python server.py` after changing the file. Existing process variables take precedence. For a one-session key override, start with `python server.py --gemini` and enter it at the hidden prompt. Only the server launcher reads the root file, so running the tests does not load your saved key. Never share `.env` or include it in an archive.

Select **Use Gemini for this run** on a sales task to allow sending the goal and specialist instructions to Google. Use synthetic goals only. The checkbox starts unchecked. Each model request contains one instruction. The service sends no ledger, agent profile, stored memory or inbox. The coordinator and specialists share one HTTP client, two concurrent slots and up to five classifications per run. Quota and billing depend on the configured account. Attack lab exercises do not use Gemini. Invalid responses and timeouts fall back to the offline classifier and appear in Activity. The model cannot change permissions, choose a score or approve a result. Tests use simulated Gemini replies.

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
