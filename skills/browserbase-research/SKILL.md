---
name: browserbase-research
description: Use Browserbase to ask Gemini or research a public question with Gemini or Perplexity and return cited evidence.
---

# Research with Browserbase

Use [browserbase.py](scripts/browserbase.py) from this skill's directory. The runner requires Python 3.10 or later and reads `BROWSERBASE_API_KEY` from the shell environment. The optional `BROWSERBASE_AGENT_ID` selects a custom Browserbase agent that can access public websites.

Use the user's question and matching criteria as the query. Run `python3 scripts/browserbase.py find -- "QUERY"` with the user's query as one argument. For a preview, use `find --dry-run -- "QUERY"`. Keep API keys and private account details out of the query.

The default search tells Browserbase to use Perplexity and follow its original citations. If Perplexity is unavailable, report the blocker. Use `find --direct` when the request permits direct research using Browserbase.

For conversational Gemini output, use `python3 scripts/browserbase.py ask-gemini -- "PROMPT"`. For citation-backed Gemini research, use `python3 scripts/browserbase.py find --provider gemini -- "QUERY"`. Use `BROWSERBASE_CONTEXT_ID` or `--context-id` for an existing signed-in context selected by the user. If the site requires sign-in or verification, report what appeared. Have the user sign in through Browserbase Live View before reusing the context.

Save the reported run ID. Inspect the resulting JSON for the outcome and use the [recovery skill](../browserbase-recovery/SKILL.md) if the run is interrupted. Apply the [verification skill](../browserbase-verification/SKILL.md) before relying on the evidence.
