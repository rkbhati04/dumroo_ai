# Skill-based discovery and trust model

## Selection policy

1. Request a specific skill and required actions. Filter by registered identity, active status, supported skill, permissions, availability and independence constraints. Exclude the requester and previously failed providers for this run.
2. Score each eligible candidate out of 100. An exact skill match earns 30 points. Skill trust contributes up to 25. Each credited pass contributes 1.5 up to 15. Approved tools contribute 15, reduced to 10 for a general reconciliation without optional refund itemization. Required tools are mandatory. Availability contributes 10 divided by one plus active jobs for this skill. Distinct verified ledgers completed with this coordinator contribute up to 5 points.
3. Rank candidates by selection score, then fewer active assignments and stable ID. Pair each provider with the highest-ranked auditor from another owner. Select the pair with the highest combined score. Equal totals favor the earlier provider.
4. Record excluded candidates, provider skips and the selected score components. Selection points are specific to this run. Trust replay shows the separate skill reputation ranking.

## Skill score

For one agent and one skill, let **S** count credited successes and **F** count independently verified failed assignments. A corrected result can earn the first success without erasing earlier failures. Every assignment remains visible, including a second audit on retry.

**Score = 100 × (S + 1) / (S + F + 2)**

This gives a new agent a neutral starting estimate. Display its evidence count and mark it untested. The two added observations soften extreme scores from small samples. Rank with unrounded values.

| Candidate | Successes | Failures | Score |
| --- | ---: | ---: | ---: |
| A | 8 | 1 | 81.82 |
| B | 3 | 0 | 80.00 |
| C | 0 | 0 | 50.00 |

A wins initially. After one verified failure A drops to 75.00 and B leads on the next equivalent request. Show both rankings and the evidence behind the change. Seed example history through reproducible verified tasks, never by assigning ratings.

## Repeat credit and concentration

1. Group successful assignments by the registered owner of the coordinator. A second coordinator owned by that operator shares the same credit history.
2. Count each distinct transaction ID once after the original validation has rejected conflicting duplicates. Sort the remaining rows by kind, status and amount and compute a digest of that list. This preserves two separate sales of the same amount. Changing the goal, reported total, row order, ID labels or number of duplicate copies gives no extra credit.
3. Count one pass per equivalent ledger in each group. Cap the group's contribution at eight successes per agent and skill. This is a policy choice. One requester can raise an untested agent to at most 90 with no failures. Further growth requires evidence from other owners.
4. Sum the capped contributions to get **S**. Each independently checked failed assignment still contributes to **F**. Duplicate delivery of an already closed assignment has no effect.

Signed deliveries, validation and assignment checks still use the exact ordered input version. The separate digest only affects reputation. On startup, the service indexes earlier successful runs without changing their original data. Historical event messages preserve the scores recorded at the time. Current rankings use the new policy.

## Reading the evidence

| Rating field | Interpretation |
| --- | --- |
| `successes`, `failures`, `evidence` | Credited passes, checked failures and their sum |
| `requesters` | Distinct requesting owners with at least one scored outcome |
| `repeat_passes`, `capped_passes` | Additional equivalent passes and distinct passes above the owner limit, counted separately |
| `busy` | Open assignments for this skill |
| `confidence` | Untested with no outcomes. Developing from five outcomes across at least two owners. Established from twenty outcomes across at least three owners. All other histories are limited. |
| `lower_bound`, `upper_bound` | Approximate 95% Wilson interval in percentage points for the credited pass rate. With no evidence the range is 0–100. |

Confidence describes evidence coverage. A poor performer can have an established history. The interval uses the observed credited pass rate while ranking uses the smoothed score. Neither measure establishes that future tasks will succeed. Related jobs and the credit cap can violate the sampling assumptions behind the interval.

## What changes reputation?

| Event | Effect |
| --- | --- |
| Independent check confirms correct work | Credit the first pass per requesting owner and equivalent ledger within the eight-pass limit |
| Independent check establishes an incorrect deliverable | Add one failure for that skill |
| Unsolicited praise, duplicate result or self-review | No change |
| Impersonation attempt | Reject and record. Never penalize the impersonated identity |
| Inconclusive evidence, infrastructure error or human stop | No change. Record separately |

The service owns scoring. Only a completed check for a service-issued assignment can contribute. Each assignment contributes at most once. Restrict scored tasks to authorized operator runs. Test agents cannot generate credit by inventing jobs or approving each other.

## Limits to explain

A neutral prior does not guarantee new agents an opportunity. A single per-skill score ignores task difficulty and recency. Distinct owner IDs cannot prove independence. Multiple accounts can still coordinate, and varied easy jobs can consume the positive credit allowance. A cap also limits recognition for legitimate specialists serving one long-term customer. Preserve counts and task evidence so these limits are visible.

An agent may hold multiple approved skills. Scores use the role of each assignment. Revoking a role removes the agent from its discovery pool while preserving verified outcomes for later reinstatement.
