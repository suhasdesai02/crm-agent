#!/usr/bin/env python3
"""
crm_agent.py — a tool-using agent for a mock CRM.

Usage:
    python crm_agent.py "Add a contact: Jane Doe at Acme Corp, jane@acme.com"
    python crm_agent.py "Create a $50000 deal for Acme Corp in the proposal stage, for Jane Doe"
    python crm_agent.py "How many open deals does Acme Corp have?"
    python crm_agent.py "Find Jane Doe's contact info, then create a deal for her worth 20000 at negotiation stage" --verbose

Requires ANTHROPIC_API_KEY.
"""

import argparse
import json
import os
import sys

import anthropic

import mock_crm

MODEL = "claude-sonnet-4-6"
MAX_AGENT_TURNS = 6  # safety cap so a confused agent can't loop forever

# ---------- Tool schemas ----------
# These are descriptions Claude reads to decide WHICH tool to call and
# WHAT arguments to pass. Claude never runs this code directly — it only
# ever requests a call; our code (execute_tool) does the actual execution.

TOOLS = [
    {
        "name": "create_contact",
        "description": "Create a new CRM contact.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Full name of the contact"},
                "company": {"type": "string", "description": "Company the contact works at"},
                "email": {"type": "string", "description": "Contact's email address"},
            },
            "required": ["name", "company", "email"],
        },
    },
    {
        "name": "search_contacts",
        "description": "Search existing contacts by name or company (case-insensitive, partial match).",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search term — a name or company"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "create_deal",
        "description": "Create a new deal linked to an existing contact.",
        "input_schema": {
            "type": "object",
            "properties": {
                "contact_id": {"type": "integer", "description": "ID of the contact this deal is linked to"},
                "company": {"type": "string", "description": "Company the deal is with"},
                "amount": {"type": "number", "description": "Deal value in USD"},
                "stage": {
                    "type": "string",
                    "enum": ["prospecting", "proposal", "negotiation", "closed_won", "closed_lost"],
                    "description": "Current stage of the deal",
                },
            },
            "required": ["contact_id", "company", "amount", "stage"],
        },
    },
    {
        "name": "get_deals",
        "description": "Get all deals associated with a company.",
        "input_schema": {
            "type": "object",
            "properties": {
                "company": {"type": "string", "description": "Company name to look up deals for"},
            },
            "required": ["company"],
        },
    },
]


def execute_tool(name: str, tool_input: dict):
    """Dispatch a tool call by name to the actual mock_crm function.

    Returns (result_or_error_dict, is_error: bool) so the caller can tell
    Claude whether the call succeeded or failed.
    """
    try:
        if name == "create_contact":
            return mock_crm.create_contact(**tool_input), False
        elif name == "search_contacts":
            return mock_crm.search_contacts(**tool_input), False
        elif name == "create_deal":
            return mock_crm.create_deal(**tool_input), False
        elif name == "get_deals":
            return mock_crm.get_deals(**tool_input), False
        else:
            return {"error": f"Unknown tool '{name}'"}, True
    except (ValueError, TypeError) as e:
        return {"error": str(e)}, True


def run_agent(client: anthropic.Anthropic, user_request: str, verbose: bool = False):
    """Run the tool-calling loop until Claude stops requesting tools or we hit the turn cap."""
    system_prompt = (
        "You are a CRM assistant. Use the available tools to fulfill the user's "
        "request. Some requests require multiple tool calls in sequence (e.g. "
        "finding or creating a contact before creating a deal for them).\n\n"
        "Before each tool call, re-read the user's ORIGINAL request in full and "
        "list every relevant detail they already gave you (amounts, stages, "
        "names, emails, etc.) — do not ask the user for information they already "
        "provided, even if several tool calls have happened since. Only ask a "
        "clarifying question for details that are genuinely missing from the "
        "original request.\n\n"
        "Once you have completed the request, summarize what you did in plain language."
    )

    messages = [{"role": "user", "content": user_request}]
    total_input_tokens = 0
    total_output_tokens = 0

    for turn in range(MAX_AGENT_TURNS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=system_prompt,
            tools=TOOLS,
            messages=messages,
        )
        total_input_tokens += response.usage.input_tokens
        total_output_tokens += response.usage.output_tokens

        # Claude is done (no more tool calls requested) — return the final text.
        if response.stop_reason != "tool_use":
            final_text = "".join(b.text for b in response.content if b.type == "text")
            return final_text, turn + 1, total_input_tokens, total_output_tokens

        # Claude wants to call one or more tools. Append its turn, then
        # execute each requested tool call and append the results.
        messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue

            if verbose:
                print(f"  [turn {turn + 1}] calling {block.name}({json.dumps(block.input)})")

            result, is_error = execute_tool(block.name, block.input)

            if verbose:
                label = "ERROR" if is_error else "result"
                print(f"    -> {label}: {json.dumps(result)}")

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": json.dumps(result),
                "is_error": is_error,
            })

        messages.append({"role": "user", "content": tool_results})

    return "Reached the maximum number of agent turns without finishing.", MAX_AGENT_TURNS, total_input_tokens, total_output_tokens


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a tool-using CRM agent.")
    parser.add_argument("request", help="Natural-language request for the agent")
    parser.add_argument("--verbose", action="store_true", help="Show each tool call and its result")
    args = parser.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY environment variable is not set.", file=sys.stderr)
        return 1

    client = anthropic.Anthropic(api_key=api_key)

    try:
        answer, turns_used, in_tok, out_tok = run_agent(client, args.request, args.verbose)
    except anthropic.APIStatusError as e:
        print(f"API error ({e.status_code}): {e.message}", file=sys.stderr)
        return 1
    except anthropic.APIConnectionError as e:
        print(f"Connection error: {e}", file=sys.stderr)
        return 1

    print(f"\n{answer}")
    if args.verbose:
        print(f"\n[{turns_used} agent turn(s), {in_tok} input tokens, {out_tok} output tokens]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
