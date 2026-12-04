"""JSON Schema: what Pydantic generates, a hand-written strict schema, and
where value-level rules have to live instead.

Run:  python 05-json-schema.py
Needs: OPENAI_API_KEY (the last section only; the rest is offline)
"""

import json
import os
import re
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

TEXT = "Ticket: bulk import drops rows. Reported by ana@acme.io. Blocking their launch."


# ---------------------------------------------------------------------------
# 1. Pydantic -> JSON Schema. Read what the model will actually see.
# ---------------------------------------------------------------------------
class Reporter(BaseModel):
    email: str = Field(description="Contact email exactly as written in the text.")
    name: str | None = Field(description="null if not stated")


class Ticket(BaseModel):
    title: str = Field(description="Max 8 words, imperative mood.")
    status: Literal["open", "closed"]
    priority: int = Field(description="1 = highest, 5 = lowest")
    tags: list[str]
    reporter: Reporter


# ---------------------------------------------------------------------------
# 2. A hand-written STRICT schema. Note: every property in `required`,
#    additionalProperties false everywhere, optionality via nullable type.
# ---------------------------------------------------------------------------
STRICT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": "Max 8 words, imperative mood.",
        },
        "status": {"type": "string", "enum": ["open", "closed"]},
        "priority": {
            "type": "integer",
            "description": "1 = highest, 5 = lowest. Blocking work is always 1.",
        },
        "tags": {"type": "array", "items": {"type": "string"}},
        "reporter": {
            "type": "object",
            "properties": {
                "email": {"type": "string", "description": "Exactly as written."},
                "name": {"type": ["string", "null"], "description": "null if absent"},
            },
            "required": ["email", "name"],
            "additionalProperties": False,
        },
    },
    "required": ["title", "status", "priority", "tags", "reporter"],
    "additionalProperties": False,
}


# ---------------------------------------------------------------------------
# 3. Value rules strict mode won't enforce -> enforce them here.
# ---------------------------------------------------------------------------
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)


def validate_business_rules(data: dict) -> list[str]:
    problems: list[str] = []
    if not 1 <= data["priority"] <= 5:
        problems.append("priority out of range 1-5")
    if len(data["title"].split()) > 8:
        problems.append("title longer than 8 words")
    if not EMAIL_RE.match(data["reporter"]["email"]):
        problems.append("reporter.email is not a valid email")
    if not data["tags"]:
        problems.append("tags must not be empty")
    return problems


def main() -> None:
    print("=" * 70 + "\n1. SCHEMA PYDANTIC GENERATES (note $defs + $ref)")
    print(json.dumps(Ticket.model_json_schema(), indent=2))

    print("=" * 70 + "\n2. HAND-WRITTEN STRICT SCHEMA")
    print(json.dumps(STRICT_SCHEMA, indent=2)[:400] + "\n  ...")

    if not os.getenv("OPENAI_API_KEY"):
        print("\n(set OPENAI_API_KEY to run section 3)")
        return

    from openai import OpenAI

    client = OpenAI()
    print("=" * 70 + "\n3. USING THE RAW SCHEMA AGAINST THE API")
    res = client.responses.create(
        model="gpt-4.1-mini",
        instructions="Extract one ticket from the text.",
        input=TEXT,
        text={
            "format": {
                "type": "json_schema",
                "name": "ticket",
                "schema": STRICT_SCHEMA,
                "strict": True,
            }
        },
        temperature=0,
    )
    data = json.loads(res.output_text)
    print(json.dumps(data, indent=2))

    print("\n4. VALUE RULES CHECKED IN PYTHON")
    problems = validate_business_rules(data)
    print("  OK - no violations" if not problems else f"  violations: {problems}")


if __name__ == "__main__":
    main()
