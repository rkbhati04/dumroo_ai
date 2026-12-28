# AI assistance log

| Stage | AI contribution | Review and evidence |
| --- | --- | --- |
| Brief comparison | ChatGPT compared the requirements, scoring criteria and scope of the three hackathon briefs | [Requirements](REQUIREMENTS.md) |
| Technical concepts | ChatGPT explained discovery, identity verification and work validation | [Architecture](ARCHITECTURE.md) |
| Design | Codex drafted the ledger task, score, test cases and architecture | [Architecture](ARCHITECTURE.md) |
| Development | Codex wrote the Python service, classifier, agent tools, dashboard, tests and documentation | Local automated and browser checks recorded in [security](SECURITY.md) and [README](../README.md) |
| Corrections | A test imported the denial exception from the wrong module. Printing rupee and arrow symbols failed in a Windows console. An API test initially ran the task too fast to interrupt reliably. | Fixed the import, escaped console-only output and extended the test execution window. A separate test stops work after assignments open. All 17 tests passed. |

The service also checks an auditor's verdict against the original records. A second agent can make mistakes. The optional model adapter has a mocked test only. No hosted model was used for runtime verification.

## 28 December development

Codex implemented ranked pair search, repeated-success limits, scoped delivery checks, private prior-report lookup, discrepancy follow-ups, custom synthetic rows and run-specific Stop controls. The original search stopped on an owner conflict and the previous score counted repeated passes. Regression tests cover both corrections, changed work and failed assignments. A Windows shell encoding issue replaced rupee symbols in new timeline text with question marks. The affected strings were corrected using UTF-8. Model timeout handling was exercised with a stub.

## Managed skills and delivery drafts

Codex added persistent skill permissions and tests for concurrent owners, revocation and role isolation. Codex also prepared the proposal and captioned walkthrough using synthetic browser captures. The initial PDF render lost its print styling in the app page. Rendering in a separate blank browser page restored the A4 layout. No hosted model was used for agent execution.

## Agent directory and Gemini

Codex implemented search, multiple tool grants at creation, optional tool checks, private memory migration and the shared Gemini adapter. Moved pending-row validation before assignment closure during review. Browser checks covered owner and peer views, multiple tools and revocation. Tests used simulated Gemini responses and no live key.

## Parallel development pass

Codex split trust scoring, HTTP guardrails, Gemini limits and directory UI among three parallel agents. The main agent wrote the standalone search and relationship API and added cross-assignment checks. A defensive role check was added for restored trust sort selections. New defaults include an eight-success credit ceiling per requesting owner, agent and skill, plus per-process request budgets. These choices await evaluation. The user deferred integration and tests. Prior test counts apply only to the preceding build.

## Integration follow-up

The user then requested integration and testing. Codex connected directory search and relationship history to the authenticated router. Parallel checks added trust backfill, abuse limit, provider recovery and directory regression coverage. The browser harness initially tried to read a score before asynchronous results arrived. It now waits for the result. The rerun passed, alongside 45 automated tests. Gemini remained mocked.

## Workspace redesign

Codex split the dashboard into task-specific templates and browser modules, created a role-based availability map and grouped run evidence under expandable entries. Mobile review revealed that fragment navigation could skip the header and full filters crowded out results. Routes now use a slash after the hash and narrow screens collapse directory filters. The browser check initially assumed a fixed team size in a workspace with a shared agent. An isolated synthetic workspace verified the final flows and all five mobile views.

Codex reorganized the agent dialog into Overview, Memory and Inbox. The profile fetches private content on demand. An isolated Chrome run checked owner and peer views, keyboard navigation, a signed test message and the mobile layout.

## Project layout and local configuration

Codex separated frontend and backend files, split identity, memory, messaging, model access and agent roles, and added an allowlisted .env loader plus a blank template. The first test run exposed a missing Refused import after moving signature checks. Restoring it brought the full suite to 47 passing tests. An initial local check selected the first visible agent, which need not be an owned coordinator. Selecting by ownership and capability fixed the check. The restarted server rejected the impersonation attempt. No live Gemini request was made.

## Agent directory and profiles

Codex replaced repeated tool lists and trust meters in the directory with shared cards. Every profile has Overview and Skills. Memory, Inbox and management controls remain owner-only. An isolated Chrome check covered the four starter agents and a newly created agent with three skills, including keyboard navigation and mobile layout. All 45 tests outside the configuration suite passed. No live Gemini request was made.

## Skill descriptions and trust evidence

Codex added plain-language skill descriptions and compact per-skill trust rows. Untested skills show the starting score. Scored skills expand to show supporting metrics. The calculation is unchanged. Eleven targeted tests passed and Chrome checks covered scored and untested profiles.

## Agent collaboration cards

Codex added a run view that groups signed workflow steps by participant. It uses recorded deliveries and status updates. Browser checks covered live assignments, retained work log expansion, hover, mobile layout and cancellation. The test suite passed 45 tests with configuration tests excluded.

## Agent card stacks

Codex moved the run timeline into participant work logs and grouped cards into stacks of up to four. Run-wide events sit with the coordinator and specialist outcomes sit with the relevant assignment.

## Planning and allocation

Codex implemented structured goal analysis, bounded ledger plans, clarification and independent team selection. An initial integration test exposed a missing provider skip explanation during pair selection. Restoring it brought the suite to 48 passing tests with configuration tests excluded. Chrome verified clarification, the plan and score breakdown. Gemini responses were simulated.

## Finalization and deployment prep

Codex produced `docs/PROPOSAL.md`/`.pdf`, `docs/help_doc.md`/`.pdf`, `docs/Relay_submission.pdf`, `Dockerfile`, `.dockerignore`, `backend/hosted.py`, and `tests/test_hosted.py`. Antigravity verified all 49 non-config tests (`python -m pytest -q --ignore=tests/test_config.py`), removed leftover draft phrasing in `docs/ARCHITECTURE.md`, `docs/COLLABORATION.md`, and `docs/SECURITY.md`, added live deployment and deliverable links to `README.md`, and updated `HANDOFF.md`. Required AI disclosures remain in this log, `docs/PROPOSAL.md`/`.pdf`, and `docs/Relay_submission.pdf`. Docker was not installed locally, so container build remains unverified on this machine.
