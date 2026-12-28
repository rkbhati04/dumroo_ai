# Skill-based discovery and trust model

## Selection policy

1. Request a specific skill and required actions. Filter by registered identity, active status, supported skill, permissions, availability and independence constraints. Exclude the requester and previously failed providers for this run.
2. Rank eligible agents using verified history for the requested skill. Do not transfer reputation across skills.
3. Break ties by fewer active assignments, then stable agent ID for reproducibility. Record the candidate list, exclusions, score inputs and winning reason.
4. Try providers in rank order until an independent auditor qualifies. Record skipped providers and the reason. If nobody qualifies, explain the missing capability or permission. Never silently widen access.

## Starting formula

For one agent and one skill, let **S** count distinct successful (requesting coordinator, ledger version) pairs and **F** count independently verified failed assignments. A corrected result can earn the first success without erasing earlier failures. Repeated passes stay visible without further credit, including a second audit on retry. Changing the reported figure alone does not change the ledger version. Historical scores are recomputed from assignments. New coordinator IDs and reordered rows can still produce new credit.

**Score = 100 × (S + 1) / (S + F + 2)**

This gives a new agent a neutral starting estimate. Display its evidence count and mark it untested. The two added observations soften extreme scores from small samples. Rank with unrounded values.

| Candidate | Successes | Failures | Score |
| --- | ---: | ---: | ---: |
| A | 8 | 1 | 81.82 |
| B | 3 | 0 | 80.00 |
| C | 0 | 0 | 50.00 |

A wins initially. After one verified failure A drops to 75.00 and B leads on the next equivalent request. Show both rankings and the evidence behind the change. Seed example history through reproducible verified tasks, never by assigning ratings.

## What changes reputation?

| Event | Proposed effect |
| --- | --- |
| Independent check confirms correct work | Add one success for the first pass per coordinator and ledger for that skill |
| Independent check establishes an incorrect deliverable | Add one failure for that skill |
| Unsolicited praise, duplicate result or self-review | No change |
| Impersonation attempt | Reject and record. Never penalize the impersonated identity |
| Inconclusive evidence, infrastructure error or human stop | No change. Record separately |

The service owns scoring. Only a completed check for a service-issued assignment can contribute. Each assignment contributes at most once. Restrict scored tasks to authorized operator runs. Test agents cannot generate credit by inventing jobs or approving each other.

## Limits to explain

A neutral prior does not guarantee new agents an opportunity. A possible later improvement is a supervised trial on a low-risk task. A single per-skill score ignores task difficulty, recency and confidence beyond smoothing. Distinct owner IDs reduce obvious conflicts but cannot prove independence. Repeated easy jobs and colluding owners remain risks. Preserve counts and task evidence so these limits are visible.

An agent may hold multiple approved skills. Scores use the role of each assignment. Revoking a role removes the agent from its discovery pool while preserving verified outcomes for later reinstatement.
