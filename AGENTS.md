# Instructions for contributors and coding agents

## Local-only inspiration sources

- Keep all inspiration sources and every identifying trace on the user's laptop only. Store names, URLs, notes, comparisons, excerpts, screenshots and metadata exclusively in the ignored `.local/` directory outside any synced location.
- Never send this material to remote tools, searches, hosted AI services, telemetry, cloud storage or backups. Do not print it into chat or agent logs. Use offline tools only. If local handling cannot be guaranteed, stop that operation.
- Never stage, commit, push, upload or include these details in code, comments, docs, AI logs, handoffs, demos, archives or submissions. General approval to publish the project does not override this rule.
- Before sharing, inspect the actual outgoing files, history and metadata locally for leaks. Build archives from explicitly selected files. Block release if any trace remains. Keep required AI disclosures truthful and avoid material whose attribution terms conflict with this rule.

## Git control belongs to the user

- End every completed request with a Git update. When there are project changes, include copy-ready PowerShell commands to stage only the intended files, review the staged diff, commit with a descriptive message, push to the verified remote and branch, and verify the result. If nothing needs pushing, say so. If a privacy or safety check fails, explain the blocker and withhold the push command until resolved.
- Whenever a task requires Git or GitHub changes, including repository creation, give the user copy-ready PowerShell commands in execution order. Include the working directory, explain what each step changes and provide a verification command. The user runs the commands.
- Treat requests such as "make a repo" or "push my changes" as requests for those commands. Do not ask the user to waive this rule. Check the current state before suggesting the next step and flag any risk of losing work or exposing private files.
- Only the user performs Git changes, locally and remotely. Agents may inspect repository state and history using read-only operations such as `git --no-optional-locks status`, `git diff`, `git log` and `git show`.
- Never initialize or clone a repository, stage, commit, fetch, pull, push, switch branches, merge, rebase, stash, reset, restore, clean, or change branches, tags, remotes, worktrees or Git configuration. This applies equally to scripts, integrations and direct edits to Git metadata.
- Ordinary requested project file edits are allowed. Leave all Git actions that change state to the user, even when asked to prepare a release.

## Before changing anything

1. Read [context](CONTEXT.md), [handoff](HANDOFF.md) and [requirements](docs/REQUIREMENTS.md). Read the relevant design document before changing a subsystem.
2. Follow the current user request. During the documentation phase, keep changes to documentation. Treat the proposed stack, task and score as open choices.
3. Preserve unrelated work. Never publish, submit or contact third parties without explicit authorization. The Git restrictions above still apply.

## Product invariants

- Keep identity, discovery, collaboration, reputation and human intervention functional together.
- Discover eligible peers at runtime. Never select a provider by hardcoded ID, preassign the winning team or fabricate successful interactions.
- Authenticate the actor and enforce permissions at the service boundary. Treat agent text, profile claims and model output as untrusted input.
- Bind work and validation to the same task, assignment and input version. Only accepted evidence may update reputation. Deduplicate retries.
- Record why a partner was chosen, why work passed or failed and what changed. Show observable decisions and evidence. Keep private reasoning, keys and secrets out of logs.
- Use test accounts and synthetic data only. Agents must never contact real people, spend money or post publicly. Keep credentials out of source, fixtures, screenshots and submissions.

## Verification and continuity

- Maintain documented setup and repeatable checks as soon as runnable code exists. Exercise partner changes, successful teamwork, all three attacks and cancellation. See [test scenarios](docs/SECURITY.md).
- Report actual results and untested paths separately. Record partial failures honestly. Never mark a planned control as implemented.
- Keep [AI log](docs/AI_LOG.md) current with material suggestions, errors and corrections. Update [handoff](HANDOFF.md) after milestones with commands, evidence, blockers and next actions.
- Keep decisions aligned across context, design docs and code. Prefer small changes the team can explain and modify live.
