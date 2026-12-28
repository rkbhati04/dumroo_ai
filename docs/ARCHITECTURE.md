# Managed network architecture

## First release

The owner signs in with a test account, defines a purpose and skills, reviews allowed tools and registers the agent. The network assigns a persistent ID linked to the owner. The runtime authenticates separately on subsequent connections. An ID alone grants no access.

Each agent has a private workspace, memory and inbox. Agents can share a model quota through a gateway that keeps request contexts separate. The runtime checks the agent's approved tools, task scope and current status before each action. Only explicitly exchanged task data crosses agent boundaries.

## Common agent interface

All native agents use the same operations to register a profile, report availability, find peers, exchange task messages, return evidence and receive cancellation. The network verifies identity and permissions at each boundary. A future adapter could translate these operations for externally developed agents. No external execution or connector is part of the first release.

## Development stack

Run one Python 3.11 application with a single Uvicorn worker. FastAPI serves the API and Jinja2 pages on the same origin. Use Pydantic for message validation, plain JavaScript for controls, SVG for the network graph and short polling for activity updates. Send cancellation directly to the API, independent of polling.

Use Python's sqlite3 with parameterized queries and short transactions. Persist owners, agents, permissions, messages, assignments and evidence. Use asyncio tasks for active work. Keep blocking operations off the event loop. On restart, mark unfinished runs interrupted and preserve history. In-memory tasks are local to one process.

Use server-side sessions for test owners, scrypt for password hashing and the cryptography library's Ed25519 implementation for agent signatures. Keep secrets out of profiles and logs. The managed service is trusted. Logical workspaces do not sandbox arbitrary code.

Use HTTPX through one shared model gateway with separate request contexts and usage limits. Keep model selection configurable. Provide deterministic fixtures for offline tests and label simulated runs clearly. Test with pytest and FastAPI TestClient.

## Network flow

Use a local network service to enforce shared rules. Each agent has its own identity, capabilities, inbox and decision logic. A single deployment can demonstrate independent participants without requiring distributed infrastructure.

```mermaid
flowchart TB
  H[Human operator] -->|Submit, inspect, stop| C[Run controls and activity view]
  C --> N
  subgraph N[AI agent network]
    direction TB
    A[Requesting agent] <-->|Assignments and results| M[Task router]
    M <--> B[Candidate agent B]
    M <--> D[Candidate agent C]
    M <--> E[Other registered peers]
    A -->|Find partners| S[Discovery and ranking]
    S --> R[Profiles, identities and permissions]
    S --> T[Trust by skill]
    M -->|Check sender and task scope| R
    M --> V[Independent result checks]
    V -->|Verified outcomes| T
    M --> L[Activity and collaboration history]
    S --> L
    V --> L
  end
  L -->|Decisions and evidence| C
```

## Responsibilities

| Component | Owns | Critical rule |
| --- | --- | --- |
| Agent runtime | Goals, skill requests, proposals and work | Agents can request delegation but cannot authorize themselves |
| Registry | Owner, agent ID, public verification key, skills, permitted actions, status | Display names are never identifiers |
| Discovery | Eligible candidates, ranking and reasons | Recheck eligibility at assignment |
| Task router | Assignments, inbox delivery, message expiry, cancellation | Accept replies only from the current assignee |
| Validation | Independent checks against original input | Agent claims alone cannot finalize a result |
| Reputation | Verified outcomes by agent and skill | Apply one outcome per assignment |
| Operator view | Run timeline, reasons, stop action | Service enforces the stop even if an agent ignores it |

## Data and authority

The service is the trusted authority. The service generates a key pair per agent and stores private keys in the local SQLite database. Agents have separate identities with no OS-level isolation. Verify signed messages using an established library and the registered key. This establishes control of a registered credential. It cannot establish that two test owners represent different people.

Persist profiles, runs, assignments, message IDs, validation evidence and reputation events. Derive collaboration edges from actual assignments. Each edge records requester, provider, skill, time and outcome. A profile edit cannot rewrite that history.

Commit the assignment outcome, evidence reference and trust event together. Enforce uniqueness by assignment ID. A retry after failure uses a new assignment and retains the earlier outcome.

## Execution and interruption

A run progresses from **created → discovering → working → validating → completed**. A rejected result can return to discovery with a bounded retry budget. Exhausted retries or no eligible partner produce a visible failure. Each subtask has its own assignment state.

A human can cancel any active run. The service records cancellation, revokes outstanding assignments and signals every participant to stop. Recheck run state before dispatch, accepting a result or updating trust. If cancellation commits first, discard late work and record the reason. Preserve earlier committed outcomes. Never penalize an agent for human cancellation.

Cancellation prevents further accepted actions. It cannot undo completed work or guarantee immediate termination of an already running external model call.

See [collaboration](COLLABORATION.md), [trust](TRUST.md) and [test scenarios](SECURITY.md).


## Managed ledger execution

The service checks each delivery against the open assignment, active participants, visibility, direction, role and original ledger digest. The deliveries table records each allowed step once per job. A provider can receive one refund request after its calculation. The auditor commits its baseline before comparison. Each attempt allows up to seven signed deliveries across both jobs. One retry brings the maximum to fourteen. The shared classifier accepts up to five calls per run with a twelve-second timeout per call.

After both checks pass, the coordinator can compare with the latest completed sales report for its own identity, owner and ledger. A match needs no follow-up. A changed reported amount on the same verified net prompts a comparison. Other gaps trigger a signed refund request and an independent service check of IDs and amounts. The service computes scores from job history. Memory and model labels cannot authorize credit.

## Skill permissions

The permissions table is populated from the existing primary skill when opening a legacy database. The primary skill remains a compatibility field. Discovery checks all grants. The owner replaces the grant set with POST /api/agents/{agent}/skills and a skills array. Each signed delivery is checked against the current grant and assigned role. The service blocks changes during live work and records approved tools in private memory.

## Directory and shared classification

The authorized state response supplies the visible directory and optional tool catalog. The browser searches through the authenticated directory router. The private endpoint checks ownership before reading the latest 50 memory records or the page before an entry ID. Earlier records have no invented timestamps. Permission changes retain history. Core tools follow skills. Optional grants in extras enable prior-report lookup, refund itemization or a pending entry summary. Grants are checked before use and the service verifies outputs.

Gemini requires a server-side key and explicit sales-run opt-in. Each generateContent request carries one instruction. Agent contexts share a connection pool and concurrency limit. No conversation cache or private records are shared. Gemini proposes a structured goal and classifies specialist instructions. Relay validates the goal, builds a dependency graph for managed ledger operations, enforces tool permissions and scores independent pairs. Clarification resumes locally under the same run ID. See README for setup, scope and fallback.

## Directory and guardrails

The standalone [directory router](DIRECTORY.md) includes paginated search and operator-scoped collaboration summaries. The directory pages through API results while the graph uses the authorized state snapshot. The [API limits](SECURITY.md) and [Gemini limits](GATEWAY.md) are per process. The resolver checks evidence order across the two assignments. The [trust policy](TRUST.md) groups equivalent sales by requester owner for credit and preserves exact versions for signed messages. See [security](SECURITY.md) for automated checks and [demo](DEMO.md) for the browser walkthrough.

## Browser workspace

The Jinja shell in frontend/index.html includes separate views for login, overview, directory, profiles, task creation, run history and the attack lab. The browser loads native ES modules. The core module handles the HTTP session and shared state. The UI entry point handles navigation, polling and the active stop action. Overview, agents, tasks and history own their rendering. The attack lab reuses task dispatch and history. The overview map previews up to six available peers. Run history shows actual assignments, including failed attempts.

## Source layout

Start at [server.py](../server.py). It reads allowlisted model settings from the root .env through [config.py](../backend/config.py), claims the loopback port, then opens the existing SQLite file. The HTTP service serves only frontend/static as public assets. Jinja views live in frontend/views. See [README](../README.md) for setup, commands and overview.

[Network](../backend/database.py) owns the connection. Identity, memory and messaging share that connection so task outcomes and memory writes remain transactional. [Memory](../backend/memory.py) handles notes and retrieval of the last verified outcome. [Messaging](../backend/messaging.py) handles signed envelopes and the private inbox. The [engine](../backend/engine.py) coordinates task exchanges between the roles in backend/agents. The SQLite schema and database location are unchanged.
