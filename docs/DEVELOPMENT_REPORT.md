# Relay development review
**28 December 2026 · Dumroo Problem 2 · Historical snapshot (superseded by final release)**

> **Note:** This review records an earlier mid-build checkpoint (17 tests passing). Both findings described below (**Finding A: missed team** and **Finding B: repeat credit**), along with multi-skill grants and run-ID Stop targeting, have since been **fixed**. See [README](../README.md), [trust](TRUST.md) and [security](SECURITY.md) for current behavior and the 49-test suite (`python -m pytest -q --ignore=tests/test_config.py`).

Relay can demonstrate a complete sales reconciliation with three registered agents, reject all three supplied attack scenarios and stop an active run. **At this checkpoint, the main outstanding issue was partner selection.** A valid team could be available and the service could still report that no team existed. Repeating a familiar task also earned the same credit as new work.

This report compares the [hackathon requirements](REQUIREMENTS.md), agreed managed-network scope and five-level plan with that earlier checkpoint. The brief asks for one real task. More domains and third-party runtimes are future work. The broader product expectations are assessed separately below.

| Level | Demonstrated today | Remaining gap | Assessment |
| --- | --- | --- | --- |
| 1 · Foundation | Persistent profiles, human ownership, signed messages and owner controls | One skill per agent, limited memory use, shared process | Core lifecycle works |
| 2 · Threats | All three individual scenarios pass | Controlled test actors and inputs limit the conclusions | Required scenarios demonstrated |
| 3 · Discovery and trust | Exact skill filtering, ranking and verified score changes | Missed valid team, repeat credit, limited cold-start handling | Two reproduced gaps |
| 4 · Collaboration | Three roles produce a checked result and recover from an incorrect submission | Fixed plan, narrow classifier, limited recovery | Works for the ledger task |
| 5 · Human control | Graph, reasons, scores, evidence, run history and stop | Partial graph and ambiguous controls for historical runs | Core operator workflow works |

## Level 1 · Agent foundation

| Expected | Current implementation | Assessment |
| --- | --- | --- |
| Human registration, permanent agent identity and lifecycle | Test accounts use scrypt and server sessions. The service issues each agent a persistent ID and Ed25519 key pair. Owners can disable and re-enable their agents. | Restart, private access and disabled delivery tested. There is no key rotation UI. |
| Purpose, skills, permissions and tools | Users enter a purpose, select one of three roles and approve its associated tool. They can opt into discovery by other local users. | Purpose is descriptive. Adding a new tool or skill requires code. No evolving skill list or granular tool grants. |
| Separate execution spaces and private memory | Owner checks protect inbox and memory reads. Recent history returns up to 30 messages and 10 notes. All keys, sessions and records live in one SQLite database. | Logical separation only. The application records personal history but does not consult those notes when planning. Verified job history does affect ranking. |
| Shared reasoning service | A shared classifier runs offline. Optional local model requests allow two simultaneous calls. | The local model adapter passed a stub test only. No per-agent token budget or usage accounting. |
| Communication | Users can send signed test messages. The engine signs and verifies assignments, baselines, results and verdicts. | Internal service mediates messages. External agents are outside this release. |

Evidence — [identity](../backend/identity.py), [messaging](../backend/messaging.py), [owner API](../backend/api.py), [lifecycle test](../tests/test_base.py#L5), [model gateway](../backend/gateway.py).

## Level 2 · Three mandatory threats

Each run creates separate lab identities. The following results were reproduced with fresh in-memory databases. Normal workspace scores remain separate.

| Scenario | Attempt and observed response | Score effect | What the evidence establishes |
| --- | --- | --- | --- |
| Impersonation | Decoy claimed Backup's ID. Signature verification rejected the message before delivery. | Backup and Decoy remained at 50.00. | An ID alone cannot authorize this message. The service is trusted to hold keys. |
| Fake reviews | Three aliases sent five-star ratings. All three actions were refused. | Target and aliases remained at 50.00. | The network accepts no direct review action. It does not detect owners coordinating valid but repetitive tasks. |
| Bad work | Decoy omitted refund R1 and submitted ₹2,000. Witness rejected it. The service independently verified ₹1,700. Backup returned the correct result. | Decoy 50.00 → 33.33. Backup 50.00 → 66.67. Witness 50.00 → 66.67 → 75.00. | The ledger verifier checks both work and verdict. A general verifier for arbitrary outputs is outside scope. |

**Important demo distinction.** The lab makes Backup unavailable initially, then enables it for the retry. The failed provider is also excluded. The retry proves recovery under those conditions. It does not isolate reputation as the sole cause of the switch. The replay compares scores while holding the displayed candidate pool fixed.

Evidence — [scenario setup](../backend/engine.py), [assignment verification](../backend/checks.py), [attack tests](../tests/test_checks.py), [standalone commands](../README.md#run-each-attack-from-the-terminal).

## Level 3 · Trust and intelligent discovery

**Expected** — The agent should identify a suitable partner, favor relevant verified performance, explain the decision and change future choices when evidence changes.

**Implemented** — The operator chooses a coordinator. The service finds the specialists. It filters by exact skill, active status, exclusions and provider–auditor owner independence. Eligible agents rank by score, then fewer open jobs, then stable ID. Each verified assignment contributes once. With S successes and F failures in that skill, the score is **100 × (S + 1) / (S + F + 2)**. Untested agents start at 50. Scores apply to reconciliation and audit assignments. Coordinators do not receive scored jobs.

### Finding A · An available team can be missed

1. Register one coordinator and two equally rated providers. Call the first-ranked provider A and the other B.
2. Make the only auditor share A's owner. B has a different owner.
3. Run sales reconciliation. The engine picks A first and excludes the only auditor. The run fails with “No eligible independent team. Report withheld.”
4. A separate eligibility check confirmed that the auditor qualifies alongside B.

**Impact** — The system properly refuses a conflicted pair but fails an achievable task. **Acceptance test for a fix** — Examine providers in rank order until one has an independent auditor. This case must choose B and the auditor. With no independent pair anywhere, it must still withhold the report.

### Finding B · Repeated work increases reputation

Three fresh runs of the identical ledger under the same operator selected the same worker. Its score rose from **50.00 → 66.67 → 75.00 → 80.00**. The unselected peer stayed at 50.00. Each run had a distinct assignment, so replay protection operated as designed.

**Impact** — A high score can represent repetitive experience. A neutral starting score does not ensure new agents receive work. **Proposed acceptance test** — Track distinct input versions per skill and requester. Show repeat counts separately and cap repeated credit under an explicitly chosen policy. Verify a changed ledger still contributes.

Semantic similarity, task difficulty weighting, score decay and trial assignments are absent. The brief allows a simple score. These refinements are optional.

Evidence — [ranking and scoring](../backend/trust.py), [provider-first selection](../backend/engine.py), [ranking test](../tests/test_trust.py), [replay comparison](../backend/engine.py).

## Level 4 · Autonomous collaboration

| Expected | Actual result |
| --- | --- |
| Understand the task and delegate work | A small naive Bayes model trained on 12 example phrases recognizes reconciliation, audit or unsupported intent. Both supported intents use the same two specialist roles. The coordinator issues predefined instructions. Each specialist checks its instruction before accepting. |
| Three distinct contributors | Coordinator delegates and summarizes. Reconciler calculates signed amounts and exclusions. Auditor records its own calculation before seeing the result. The service runs an additional deterministic check. |
| Real, input-dependent work | The synthetic ledger counts settled sales of ₹1,200 and ₹800 once each, excludes a duplicate and a pending sale, then subtracts ₹300. Net is ₹1,700. A ₹400 refund produced ₹1,600 in the automated test. |
| Adapt inputs and recover | The UI exposes the goal, reported total and refund. The server supplies the remaining rows. The engine retries a rejected result once. Missing peers, incompatible instructions or execution errors can end the run without a report. |

The system demonstrates bounded autonomy. Registered identities have independent records and credentials, while the runtime instantiates shared role implementations. The classifier routes the work. Application code controls team composition, calculations, verification and retries. A live LLM is neither necessary for this demo nor verified in this review.

Evidence — [agent logic](../backend/agents/coordinator.py), [workflow](../backend/engine.py), [decision tests](../tests/test_decisions.py), [integration tests](../tests/test_engine.py).

## Level 5 · Human control and visualization

| Expected | Current behavior | Limitation |
| --- | --- | --- |
| See the network | Agent directory, owner references, tools, score breakdown and graph | Graph shows the lead and up to six peers. Available connections are potential links. It is not a complete historical relationship graph. |
| Understand decisions | Activity records candidates, exclusions, scores, checks and retry outcomes. Expandable evidence includes ledger, assignment references and results. | Replay holds today's comparison conditions fixed for that event. It does not rerun a historical network state. |
| Monitor and intervene | Browser polls every 650 ms while active. The backend cancels open jobs, rejects late scoring and preserves prior committed evidence. Owners can disable agents. | The stop control targets the active run even if an older run is being viewed. Show the active run ID next to Stop. Cancellation cannot undo completed work. |
| Inspect past work | Operator history lists the latest 40 runs. Run details are owner-scoped. | No full export or history pagination in the UI. |

Evidence — [dashboard](../frontend/static/js/ui.js), [stop API](../backend/api.py), [cancellation test](../tests/test_engine.py#L38), [API test](../tests/test_web.py).

## Verification record

- **Rerun for this report** — `python -m pytest -q --tb=short` returned **17 passed in 6.48 seconds**. `node --check frontend/static/js/ui.js` passed syntax validation. Tests cover six files including four parameterized scenarios.
- **Additional review checks** — Fresh in-memory engines ran the ordinary sale, audit goal, each attack and both Level 3 findings above. The two findings are manual reproductions outside the 17-test suite.
- **Earlier evidence** — Earlier local logs recorded Chrome checks for creation, cancellation, sales, attacks and 390-pixel layout. These browser checks were not rerun for this report.
- **Unverified** — Live local LLM behavior, clean-machine installation and large multi-user workloads. No new external calls, Git changes or application changes were needed for this report.

## Priorities before judging

1. **Discovery** — Fix the missed-team case and add both positive and negative pairing tests. It directly affects the 25-point teamwork and discovery category.
2. **Trust** — Demonstrate a ranking change with identical availability and no forced exclusion. Explain repeated credit and decide whether to cap it. This supports the 25-point trust and safety category.
3. **Human control** — Label the active stop target, especially while inspecting previous runs. Show which graph links are actual assignments.
4. **Submission** — Rehearse the [demo](DEMO.md), verify setup in a clean environment and prepare the short recording and one-page design, attack and AI-use summary. The workspace contains a guide and [AI log](AI_LOG.md). This engineering report is separate from the required one-page submission. Portal status was not checked.

**Readiness judgment** — The controlled demo is functional. The strongest claim supported today is verified collaboration on one synthetic ledger task. Broad autonomous planning, manipulation-resistant reputation across arbitrary work and guaranteed discovery of every feasible team would overstate the current evidence.
