# Relay · Remaining work in execution order

**Development update** — See [handoff](../HANDOFF.md) for current results. Pair search, credit limits, bounded actions, private history, discrepancy decisions and Stop targeting are implemented. The schedule below records the original plan.

**28 December 2026 · IST** — The supplied brief lists 7 PM today as the final cutoff. The original screenshot implies a 3 PM early bonus cutoff. Verify both in the portal on return. The 29th would be after the listed deadline. This is a plan for the next session. Nothing is scheduled.

**Goal** — Show a coordinator selecting a valid team, acting differently when evidence changes and explaining the decision. Keep the current three-agent ledger demo runnable throughout. The [development review](DEVELOPMENT_REPORT.md) records the baseline.

## Before adding autonomy

| Order | Budget | Action | Completion check |
| --- | --- | --- | --- |
| 1 | 15 min | Confirm portal time and problem selection. Run the 17 existing tests, start the app and confirm offline mode. Check whether a local model is available. | Record baseline, remaining time and model availability. |
| 2 | 45 min | Fix Level 3 team selection. Try providers in ranked order until an independent eligible auditor is available. Log why each skipped pair failed. | Reproduce Finding A. The second provider succeeds. Without any valid pair the run fails safely. |
| 3 | 45 min | Decide a repeat-credit policy. Proposed starting rule gives one scored outcome per requester, agent, skill and identical ledger version for successful repeats. Keep all attempts visible. Define how corrections and failures affect scoring before coding. | Repeat the same success three times without three gains. Changed work can earn credit. Failed work remains visible. Show two eligible peers switching order after verified failure with availability unchanged and no exclusion. |

## Focused autonomy work

| Order | Budget | Action | Completion check |
| --- | --- | --- | --- |
| 4 | 30 min | Define typed task, proposed action, tool input, tool result and memory records. Reuse existing run, assignment and input version IDs. | Walk through a clean ledger, a discrepancy and an unsupported goal. Each has a valid next action or a safe refusal. |
| 5 | 45 min | Implement a service-side action resolver. Validate role, approved tool, recipient, task state and input version. Bound retries, steps and model calls. | Invalid, unauthorized and cancelled actions never execute. Models cannot set scores or skip verification. |
| 6 | 30 min | Retrieve a small number of private, task-relevant verified outcomes. Separate working context from durable history. | Prior evidence can inform a follow-up decision. A second owner cannot retrieve it. Repeated jobs do not create extra trust. |
| 7 | 60 min | Connect the coordinator to the allowed actions. Let it choose a useful next step based on evidence, such as requesting a refund breakdown when a discrepancy is detected. Keep independent auditing mandatory. | Matching and mismatched totals produce different traces. Test unsupported actions, timeout and offline fallback. Label the actual reasoning mode. Only claim live model use if verified. |

## Operator experience and delivery

| Order | Budget | Action | Completion check |
| --- | --- | --- | --- |
| 8 | 30 min | Label the active Stop target when viewing older runs. Distinguish available peers from assignments. Display concise decision reasons and evidence. | Stop the active run from a historical view and verify no late score. |
| 9 | 45 min | Run the full suite, fresh setup, browser workflow and all three attacks. Check the changed refund and restart behavior. | Save actual results including any failure. Confirm no regression in the original demo. |
| 10 | 60 min | Update README, attack report and AI log. Produce the required one-page summary and short demo recording. Rehearse a live change. Inspect outgoing files locally. | User handles all Git changes and portal submission. Verify pushed code and portal receipt before cutoff. |

**Time budget** — 6 h 45 min of estimated work plus at least 1 h for interruptions and delivery. Start by 7:15 AM for the early target or 11:15 AM for the final cutoff under these estimates. Recalculate on return.

**If time shrinks** — Preserve steps 1–3, the stop-target fix, verification and submission. Reduce new autonomy to one safe decision branch using the existing runtime. Defer live model integration, broader tool support, semantic search, multiple domains and expanded graph history. Begin final checks at least two hours before the chosen cutoff. Never remove the three attacks, independent verification or cancellation to fit another feature.

## Demo sequence

1. Show owner, permissions and competing peers. Submit the synthetic goal.
2. Explain the selected partner and show three contributions reaching a checked result.
3. Run each attack. Show the attempt, response and reputation effect.
4. Repeat discovery after a failure. Show why the selection changes.
5. Stop an active run and show how late work is handled.

## Submission checklist

- [ ] Confirm the selected portal problem and remaining time.
- [ ] Verify working code from a clean setup with documented commands.
- [ ] Include independent instructions for all attacks and a short demo.
- [ ] Fit design, actual attack results, limits, omissions and [AI log](AI_LOG.md) into one page.
- [ ] Remove secrets and real data from every submission artifact.
- [ ] Rehearse a live change such as adding a skill or adjusting a ranking rule.
- [ ] Confirm authorized code push and portal submission before the deadline. Only code pushed by the event end counts according to the screenshot.

