# Relay · Project Plan

> **Status:** Initial build plan (completed). Pair selection, repeat-credit limits, bounded actions, private history, discrepancy decisions, run-specific Stop controls, the demo video, and the one-page submission PDF are implemented in the current release. See [README](../README.md) and [security](SECURITY.md) for current results.

**Goal** — Build a managed network where a coordinator selects a valid independent team, adapts when evidence changes, and explains its decisions, while keeping the three-agent sales ledger task verifiable and interruptible.

## Execution order

### 1. Core foundation and baseline verification

| Order | Focus | Completion check |
| --- | --- | --- |
| 1 | Verify requirements, offline mode, and baseline test suite | Reproducible local setup and passing baseline tests |
| 2 | Fix team discovery (pair selection) | Iterate ranked providers until an independent eligible auditor is available; log skipped pairs and fail safely when none exist |
| 3 | Define repeat-credit policy | Count equivalent successes once per requesting owner and ledger version within a cap; keep all attempts visible and verify ranking shifts after a failure |

### 2. Bounded autonomy and evidence

| Order | Focus | Completion check |
| --- | --- | --- |
| 4 | Typed task, action, tool, and memory records | Clean ledger, discrepancy, and unsupported goals each map to a valid next step or safe refusal |
| 5 | Service-side action resolver | Enforce role, approved tool, recipient, task state, and input version; models cannot set scores or skip verification |
| 6 | Scoped verified memory retrieval | Prior verified outcomes inform follow-up decisions without crossing owner boundaries or inflating trust |
| 7 | Coordinator decision branching | Matching and mismatched totals produce distinct traces; unsupported actions, timeouts, and offline fallback are handled explicitly |

### 3. Human control and final delivery

| Order | Focus | Completion check |
| --- | --- | --- |
| 8 | Clear operator controls | Label the active Stop target by run ID, distinguish available peers from active assignments, and display concise decision reasons |
| 9 | Full verification | Passing automated suite, browser workflow checks, all three attack scenarios, changed-input test, and restart behavior |
| 10 | Documentation and submission | Finalized README, attack outcomes, one-page summary, captioned demo video, and [AI assistance log](AI_LOG.md) |

## Priorities if scope had to narrow

- Preserve discovery, independent auditing, all three attack scenarios, cancellation, and verification before adding optional features.
- Defer live external model calls, broader tool catalogs, semantic search, multiple task domains, and external agent connectors until the core network is verified.

## Demo sequence

1. Show agent owner, approved tools, and competing peers, then submit a synthetic sales goal.
2. Explain the selected independent pair and trace all three contributions to the checked result.
3. Run each attack scenario and show the attempt, response, and reputation effect for both attacker and target.
4. Show how a verified failure changes ranking through **Trust replay**.
5. Cancel an active run with **Stop** and verify that late work cannot update reputation.

## Completion checklist

- [x] Working code with documented local setup and terminal commands.
- [x] Independent UI and terminal instructions for all three attacks.
- [x] Short captioned demo showing teamwork, all three attacks, and human control.
- [x] One-page summary covering design, attack outcomes, scope limits, and AI use.
- [x] Synthetic data only — no secrets, passwords, or API keys in the repository.
