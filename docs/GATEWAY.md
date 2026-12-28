# Shared Gemini limits

Sales tasks use the local classifier by default. A configured server and an explicit
operator choice enable Gemini for a sales run. Each request uses one isolated
instruction. The model receives no inbox or stored memory. The existing decision
loop handles a gateway refusal by running the offline classifier and recording
the fallback. A valid `unsupported` label is a decision, not a provider failure.

## Request budget

One application process shares two concurrent model slots. The gateway permits
24 Gemini attempts per rolling minute and 120 per rolling hour across all agents.
Every dispatched attempt counts, including provider errors and cancellation.
Exhaustion uses offline classification until enough older entries expire. These
are local safeguards and cannot guarantee zero billing or enforce a provider plan.

Instructions must fit 1,024 UTF-8 bytes. Planning requests allow 512 output tokens for strict JSON. Specialist requests allow 128 tokens for a single label. The gateway accepts uncompressed responses up to 32 KiB and requires
a completed response matching the requested contract. Each remote call has a
ten-second deadline inside the existing decision timeout. There is no automatic
network retry.

## Cooldown and reset

| Condition | Pause before another remote attempt |
| --- | --- |
| Three consecutive provider failures, timeouts or malformed replies | 60 seconds |
| HTTP 429 | 60 seconds by default. Numeric Retry-After values extend this up to one hour |
| HTTP 401 or 403 | Five minutes |

After a pause, one eligible request checks recovery. Other concurrent requests
use the offline classifier. A valid response clears the failure count and reopens
the gateway. A failed probe starts another pause. The request budget still applies.
Restarting the single worker clears in-memory counters and cooldowns. Provider
quotas remain independent. Credential changes require restarting the server.

## Verification

The offline tests cover both rolling windows, concurrent recovery, HTTP 429, credential rejection and streamed oversized replies. Follow up with cancellation during a recovery probe and malformed JSON. Verify the activity feed identifies
fallback and private inputs never appear in errors. No live key is needed.
