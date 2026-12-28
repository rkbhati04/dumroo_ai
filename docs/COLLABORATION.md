# Managed three-agent demonstration

## Human goal

“Reconcile the fictional store's daily sales. Compare net sales with the reported amount and explain any discrepancy.”

The operator supplies synthetic records and the goal. The operator never names a partner. A coordinator interprets the request, determines the required skills and requests discovery. The same workflow must work when eligible providers change.

| Participant | Responsibility | Evidence produced |
| --- | --- | --- |
| Coordinator | Plan the work, select partners, resolve disagreements and summarize | Requested skills, selection reasons and final report |
| Reconciliation agent | Identify applicable records and compute the total | Included IDs, excluded IDs, amounts and reasons |
| Audit agent | Independently reconcile the original records, compare findings and flag discrepancies | Expected total, disagreements and verdict |

Use a fourth eligible test provider to make selection observable. Keep malicious test identities separate from the three honest participants. The network verifier is ordinary service logic, outside the three agents.

## Worked fixture

All amounts are integer rupees. Include settled sales, subtract settled refunds, ignore pending entries and count exact duplicate IDs once. Reject conflicting duplicates for review.

| ID | Kind | Status | Amount |
| --- | --- | --- | ---: |
| S1 | Sale | Settled | 1,200 |
| S2 | Sale | Settled | 800 |
| S2 | Sale | Settled | 800 |
| R1 | Refund | Settled | 300 |
| S3 | Sale | Pending | 500 |

The reported figure is ₹2,000. Expected net sales are ₹1,700. Reported sales exceed net sales by ₹300, equal to the refund. This observation alone does not prove the cause.

## Interaction sequence

1. Coordinator requests reconciliation and audit capabilities. Discovery excludes disabled, unauthorized and incompatible peers. Select a different registered owner for the auditor and provider.
2. The router issues scoped assignments bound to the same immutable input version. The auditor records its own calculation before seeing the provider's answer.
3. The provider returns a structured breakdown. The auditor compares it with its calculation and returns a verdict with evidence.
4. The service recomputes the objective checks from original records. Check included IDs, exclusions, arithmetic and audit findings. A correct audit rejecting bad work can earn a positive outcome.
5. On failure, withhold the incorrect report and try another eligible provider once. Otherwise the coordinator explains the result. Verify report figures before release.
6. Record each verified skill outcome and display the next ranking. A person can stop the run at any step.

## Message contract

Every message carries a unique ID, run ID, assignment ID where applicable, sender, recipient, action, expiry, input version, payload and signature covering the message contents. The service checks authorization and replay status before delivery.

| Message | Required content |
| --- | --- |
| Discovery request | Skill, constraints and required permissions |
| Assignment | Selected participant, input reference, deliverable and deadline |
| Result | Structured evidence and assignment reference |
| Audit verdict | Independent calculation, differences and decision |
| Stop | Authorized operator, run and timestamp |

Keep model judgment separate from deterministic checks. A candidate model role is mapping a plain-language goal to required skills and explaining tradeoffs. The shared gateway uses a small offline classifier by default. This example validates structured arithmetic and evidence only. It does not establish correctness for arbitrary prose.

