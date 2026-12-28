# Agent directory API

The authenticated router in `backend/directory.py` serves the browser directory. The UI debounces search, ignores superseded results, loads 24 profiles at a time and retrieves collaboration history on demand.

## Search contract

The application factory binds the directory to the same operator session dependency as the run and profile controls. The caller cannot supply an operator ID.

`GET /api/directory?q=ledger&skill=reconcile&sort=trust&status=idle&limit=24`

| Parameter | Options |
| --- | --- |
| q | Up to 180 characters. Match all terms across ID, name, purpose, skills and granted tools. Exact names and IDs take priority in relevance order. |
| skill | coordinate, reconcile or audit |
| tool | compare_reports, refunds or pending |
| scope | all, mine, peers or shared |
| status | all, active, disabled, busy or idle |
| evidence | all, verified, failures or untested |
| sort | relevance, name, trust or evidence |
| min_score, min_evidence | Minimum unrounded score and minimum credited results for the selected specialist skill |
| limit, offset | Up to 60 profiles per page. Follow next_offset until null. |

Trust sorting, evidence sorting and numeric thresholds require a specific specialist skill. A purpose match never grants a permission. Without a selected skill the categorical evidence filter matches any specialist role. The response includes agents, total, facets and next_offset. Counts use the entire filtered set. Pages can shift as the network changes. Candidate filtering currently scans visible profiles in process. Profile this before opening it to large networks.

## Relationships

`GET /api/directory/{agent}/relationships?limit=25` returns up to 100 edges grouped by lead, provider and skill for sales runs owned by the signed-in operator. Only adjudicated assignments count. The response excludes lab activity, messages, ledger contents and private notes. Repeated passes may count as assignments without changing reputation. Unknown and inaccessible IDs return the same empty list.

## Deferred checks

Check session isolation, disabled peers, empty results, ties, page boundaries, optional grants, duplicate display names, Unicode names, duplicate credits, cross-owner private runs and out-of-scope lab records. Check pagination on large directories under frequent updates. Preserve the active coordinator selector and graph state when paging.
