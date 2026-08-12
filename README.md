# CRM Agent — a tool-using agent with Claude

A command-line agent that fulfills natural-language CRM requests by
deciding, on its own, which functions to call and in what order —
including multi-step requests where a later call depends on the result
of an earlier one.

This is Project 3 in a self-directed AI engineering learning path,
building on Project 1 (API basics) and Project 2 (RAG) — this one
introduces **tool use / function calling** and the **agent loop**, the
core mechanic behind MCP and most real agentic systems.

## How it works

```
your request → Claude decides which tool(s) to call →
your code executes the tool (against a mock in-memory CRM) →
result is fed back to Claude →
Claude decides: call another tool, or respond with a final answer
```

This can take multiple turns. For example, "create a deal for Jane Doe"
requires first finding Jane's contact ID via `search_contacts`, *then*
calling `create_deal` with that ID — Claude sequences this on its own
based on the tool descriptions, not a hardcoded script.

## Setup

```bash
pip install -r requirements.txt
```

```powershell
$env:ANTHROPIC_API_KEY = "your-key-here"
```

## Usage

```bash
# Single-step request
python crm_agent.py "Add a contact: Jane Doe at Acme Corp, jane@acme.com"

# Multi-step request — Claude must look up the contact ID before creating the deal
python crm_agent.py "Create a $50000 deal for Jane Doe at Acme Corp in the proposal stage"

# Read-only lookup
python crm_agent.py "How many deals does Acme Corp have and what stages are they in?"

# See every tool call and result as it happens
python crm_agent.py "Find Jane Doe, then create a $20000 negotiation-stage deal for her" --verbose
```

Note: the CRM is in-memory and resets every time you run the script —
there's no persistence between runs. That's intentional for this
project; the point is the agent loop, not building real storage.

## Design notes

- **Tool schemas are the entire interface.** Claude never sees
  `mock_crm.py`'s code — it only sees the `TOOLS` list: names,
  descriptions, and JSON schemas for each argument. This is worth
  sitting with: the quality of a tool's `description` field directly
  determines whether Claude calls it correctly. Vague descriptions
  produce wrong or missing tool calls — this is real prompt
  engineering, just applied to tool definitions instead of a system
  prompt.
- **`execute_tool` never raises — it always returns `(result, is_error)`.**
  A malformed or failing tool call gets turned into an error message fed
  *back* to Claude, which can then decide how to recover (retry with
  different arguments, explain the failure to the user, try a different
  approach) — instead of crashing the whole program. This is what makes
  it an agent rather than a fragile script: failure is something the
  loop can reason about, not something that kills it.
- **The turn cap (`MAX_AGENT_TURNS`) is a safety mechanism**, not a
  performance optimization. Without it, a confused agent that keeps
  deciding "I need one more tool call" could loop indefinitely, burning
  API calls. Real production agents always have some form of this —
  a turn limit, a cost budget, or a human-approval checkpoint.
- **`stop_reason` is how you know Claude is actually done.** The loop
  doesn't guess when to stop — the API response itself reports whether
  Claude wants to call more tools (`stop_reason == "tool_use"`) or has
  finished (anything else, typically `"end_turn"`).

## What's next (later projects)

- Wrap these same tools as an **MCP server**, so Claude Desktop or
  Claude Code could use this CRM directly, not just this CLI.
- Add a human-approval step before any write operation (`create_contact`,
  `create_deal`) — a real guardrail pattern for agents that can take
  consequential actions.
- Persist the CRM to a real SQLite database instead of in-memory dicts.
