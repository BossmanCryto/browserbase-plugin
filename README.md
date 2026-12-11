# Browserbase Research

A local plugin for Gemini chat and public research with Gemini or Perplexity through Browserbase. It includes skills for browser research, inspecting and resuming existing runs, and verifying source evidence.

## Setup

Use Python 3.10 or newer. Set `BROWSERBASE_API_KEY` in the environment that runs the plugin. Set `BROWSERBASE_AGENT_ID` if you want to select a custom agent. The CLI's `--agent-id` flag overrides that setting. This checkout contains the portable plugin manifest and skills.

## Run from the checkout

```sh
runner=skills/browserbase-research/scripts/browserbase.py
python3 "$runner" find --dry-run 'Find the official OpenAI API error codes guide.'
python3 "$runner" find 'Use Perplexity to find the official OpenAI API error codes guide and verify its URL.'
```

The dry run previews the request without credentials. A live run prints its ID to stderr and its result as JSON. By default, the Browserbase agent is asked to search via Perplexity and follow the original citations. Use `--direct` when you want Browserbase to open or search the sources directly.

## Use Gemini

```sh
python3 "$runner" ask-gemini --dry-run 'What is 2 + 2?'
python3 "$runner" ask-gemini 'What is 2 + 2?'
python3 "$runner" find --provider gemini 'Find Google’s official Gemini web app sign-in guide and verify its URL.'
```

Both commands use the Gemini web app. `ask-gemini` returns the visible answer or the reason Gemini could not answer. Research also checks the original sources it cites. Guest access depends on what Gemini makes available in the browser session.

For features that require sign-in, use a Browserbase context you control where you have already signed into Google. The [Browserbase login workflow](https://docs.browserbase.com/platform/browser/core-features/contexts#login-workflow) explains how to save a session using Live View. Set `BROWSERBASE_CONTEXT_ID` or pass `--context-id CONTEXT_ID`. The CLI loads the saved context with `persist: false`. Signed-in chats may appear in your Gemini history. [Gemini sign-in requirements](https://support.google.com/gemini/answer/13278668)

## Recover a run

```sh
python3 "$runner" status RUN_ID
python3 "$runner" wait RUN_ID --wait-seconds 1200
python3 "$runner" messages RUN_ID
python3 "$runner" resume RUN_ID 'Use the public documentation.'
```

Use `--since CURSOR` to read the next message page. Resume only a paused run, with a non-sensitive reply. A local wait can expire while the remote run continues. Use the existing run ID to keep waiting. If a create or resume request has an uncertain outcome, inspect Browserbase before submitting it again.

| Exit code | Meaning |
| --- | --- |
| `0` | Gemini answer, match with source evidence, successful inspection, or dry run |
| `1` | Remote run failure, request error, or invalid response |
| `2` | Invalid arguments |
| `3` | Search ended without a match or Gemini could not answer |
| `4` | Run paused or the local wait expired |
| `130` | Interrupted locally |

## Test locally

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

## GitHub Codespaces

Create a Codespace from the branch containing this checkout. The dev container uses Python 3.12 and runs the test suite during setup. In the Codespace terminal, run the commands under **Use Gemini**. Add `BROWSERBASE_API_KEY` as a Codespaces secret with access to this repository for live requests. [Codespaces secret settings](https://github.com/settings/codespaces)

[Browserbase Agents API](https://docs.browserbase.com/reference/api/run-an-agent) · [Run lifecycle and results](https://docs.browserbase.com/platform/agents/how-it-works)
