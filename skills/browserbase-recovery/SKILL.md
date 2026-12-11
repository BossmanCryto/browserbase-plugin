---
name: browserbase-recovery
description: Use when a Browserbase research run is paused, interrupted, rate-limited, or needs its status or transcript checked.
---

# Recover a Browserbase run

Use the [research runner](../browserbase-research/scripts/browserbase.py) and act on the existing run ID.

- Use `status RUN_ID` for the current state, session ID when available, and any failure detail. Use `wait RUN_ID` to continue polling a pending or running search. A local wait timeout can leave the remote run active.
- For a paused run, use `messages RUN_ID` and follow `nextSince` by passing `--since CURSOR` to see the latest pause request. Pass a non-sensitive reply with `resume RUN_ID -- "REPLY"` only when the user has supplied or authorized that reply.
- If create or resume returns an ambiguous error, check the dashboard or the run status before issuing another request. The runner retries read requests and submits each create or resume request once per command.
- If the remote run is failed, stopped, or timed out, report its status and any cause. Start a new search only when the user's instructions cover that action.
