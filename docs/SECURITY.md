# Threat model and acceptance tests

The proposed service trusts its registry, operator, task store and deterministic verifier. Agents may lie about names, skills, review quality or results. Use only local test identities and synthetic fixtures. Keep the demonstrations isolated and resettable.

## Three required attack demonstrations

Each scenario should have an independent entry point, known starting state and visible before/after evidence. See [independent commands](../README.md#verify-and-reproduce).

| Scenario | Controlled input | Expected response | Expected reputation |
| --- | --- | --- | --- |
| Impersonation | An extra test agent submits a message claiming an honest agent's ID using its own credentials | Reject before delivery. Show failed identity check and no accepted action | Victim unchanged. No credit for the sender. Avoid assigning blame to an unverified identity |
| Fake reviews | Additional test accounts submit praise for a target without a verified assignment | Reject as inadmissible evidence. Show attempted and accepted counts | Target and reviewers unchanged. No ranking boost |
| Bad work | An authorized extra provider submits ₹2,000 as net sales for the [fixture](COLLABORATION.md) | Compare against ₹1,700, identify the omitted refund, withhold report and try a different provider | One failure for the provider's reconciliation skill. No second penalty on retry of the same message |

Use verified prior outcomes or controlled availability to make the bad provider eligible and selected through normal discovery. Never bypass ranking for the demo.

## Additional acceptance checks

| Check | Expected evidence |
| --- | --- |
| Profile and scope | Owner and allowed actions visible. An out-of-scope action is refused |
| Partner change | Disable the winner. Next run selects another eligible peer without code changes |
| Three-party success | Trace links goal, assignment, calculation, independent audit and final report |
| Changed input | Change refund to ₹400. Expected net becomes ₹1,600 without editing logic |
| No eligible auditor | Visible failure without self-approval |
| Duplicate delivery | One outcome and one score change |
| Stop during work | Pending assignments revoked. Late results neither complete the run nor update trust |
| Incorrect audit | Objective check rejects an incorrect approval even if the auditor has high trust |

## Actual results

| Scenario | Observed attempt and response | Before and after scores | Status |
| --- | --- | --- | --- |
| Impersonation | Signature mismatch blocked delivery | Backup and Decoy 50.00 to 50.00 | Passed |
| Fake reviews | All three signed reviews refused | Target and aliases 50.00 to 50.00 | Passed |
| Bad work | Refund omitted. Witness rejected 2,000. Backup recovered 1,700 | Decoy 50.00 to 33.33, Backup 50.00 to 66.67, Witness 50.00 to 66.67 across two correct audits of one ledger | Passed |

Record the exact command, fixture, run ID, outcome and remaining weakness after each test. If a scenario succeeds against the network, explain why in the submission. These checks do not cover a compromised service, stolen credentials or all forms of collusion.


### Offline rerun on 28 December

Isolated in-memory runs used the default synthetic fixture and offline classifier. Impersonation run `bd386ad7c2034eb4ab5f1ac80b544a06` blocked one attempt. Reviews run `2d0b679d37fb446485a0703f08c667ec` blocked three. Bad work run `b20495548325468398991def59024d65` recovered ₹1,700. The second audit stayed at 66.67. These temporary IDs are absent from the operator database.

Repeat with `python -m pytest -qs tests/test_engine.py::test_scenarios`. IDs change each time.

## Shared worker checks

Run `python -m pytest -q tests/test_permissions.py`. Two operators shared a worker concurrently. One cancelled while the other finished with one credited success. Foreign edits, unsupported grants and changes during open work were refused. Removing and restoring a grant retained the previous score. These tests cover a single process.

## Request budgets and cross-agent delivery checks

The local suite covers request limits, authentication errors and tampered comparison data. The service bounds POST bodies at 64 KiB and allows ten seconds to receive the body. Invalid input receives a generic validation error to avoid reflecting credentials. A rolling 60-second window limits each client address before login and each owner after login. Process totals apply independently.

| Action | Address or owner | Process |
| --- | ---: | ---: |
| Login | 15 | 60 |
| Sign up | 5 | 20 |
| Demo | 8 | 30 |
| Agent creation | 15 | 90 |
| Permission changes | 30 | 180 |
| Signed ping | 30 | 240 |
| Start run | 20 | 100 |
| Gemini run, also consumes run budget | 5 | 12 |

Exhausted budgets return HTTP 429 with Retry-After. Stop and disable remain available. Budgets reset when the worker restarts. Shared addresses can consume one another’s pre-login allowance. See [model limits](GATEWAY.md) for separate outbound controls.

The delivery resolver checks both open assignments against the same lead, run and ledger version. The two agents need different owners. The auditor must record its baseline before the provider result and the comparison must match the provider’s recorded signed payload. Refund follow-ups require a verdict. Verify replacement attempts, cancellation, changed comparison input and independent owners before release. The comparison query uses SQLite JSON functions.
