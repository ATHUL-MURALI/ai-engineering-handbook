"""XML vs JSON, for input and for output. Four combinations, one task.

Run:  python 02-xml-json-prompting.py
Needs: OPENAI_API_KEY
"""

import json
import os
import re

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

TICKETS = [
    {"id": "T-1", "plan": "free", "text": 'Login page returns 500 {"err": "db"}'},
    {"id": "T-2", "plan": "enterprise", "text": "Typo on the pricing page"},
    {"id": "T-3", "plan": "enterprise", "text": "Bulk import silently drops rows"},
]

TASK = "Rank the tickets by urgency. Enterprise outranks free. Blocking outranks cosmetic."


def sanitise(text: str) -> str:
    """Stop user content from closing our tags."""
    return re.sub(r"</?\s*ticket\b[^>]*>", "", text, flags=re.I)


def as_xml_input() -> str:
    rows = "\n".join(
        f'  <ticket id="{t["id"]}" plan="{t["plan"]}">{sanitise(t["text"])}</ticket>'
        for t in TICKETS
    )
    return f"<tickets>\n{rows}\n</tickets>"


def as_json_input() -> str:
    return f"<tickets_json>\n{json.dumps(TICKETS, indent=2)}\n</tickets_json>"


JSON_OUT_RULES = (
    'Output JSON only: {"ranking": [{"id": string, "rank": integer, "why": string}]}. '
    "No markdown fences."
)

XML_OUT_RULES = (
    "Output XML only:\n"
    "<ranking>\n  <item id=\"...\" rank=\"1\">one short reason</item>\n</ranking>"
)


def ask(client: OpenAI, data_block: str, out_rules: str) -> str:
    system = f"You are a triage engine.\n\n# Task\n{TASK}\n\n# Output\n{out_rules}"
    return client.responses.create(
        model="gpt-4.1-mini", instructions=system, input=data_block, temperature=0
    ).output_text.strip()


def strip_fences(text: str) -> str:
    return re.sub(r"^```(?:json|xml)?\s*|\s*```$", "", text.strip())


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI()
    combos = [
        ("XML in  -> JSON out", as_xml_input(), JSON_OUT_RULES),
        ("JSON in -> JSON out", as_json_input(), JSON_OUT_RULES),
        ("XML in  -> XML out", as_xml_input(), XML_OUT_RULES),
        ("JSON in -> XML out", as_json_input(), XML_OUT_RULES),
    ]
    for label, data, rules in combos:
        raw = strip_fences(ask(client, data, rules))
        print("=" * 70)
        print(label)
        print(raw)
        if "JSON out" in label:
            try:
                print("parsed ok ->", json.loads(raw)["ranking"][0])
            except (json.JSONDecodeError, KeyError, IndexError) as exc:
                print(f"parse failed: {exc}  <- this is why you enforce a schema")


if __name__ == "__main__":
    main()
