"""Output constraints: none -> soft (prompt) -> hard (schema + validation + retry).

Run:  python 03-output-constraints.py
Needs: OPENAI_API_KEY
"""

import os
from typing import Literal

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError

load_dotenv()

QUESTION = "Our nightly ETL job failed. Give me a triage summary."
MODEL = "gpt-4.1-mini"

NONE = "You are an SRE assistant."

SOFT = """You are an SRE assistant.

# Output constraints
- Exactly 2-4 bullets. One sentence each, max 15 words.
- Severity must be one of: sev1, sev2, sev3.
- No apologies, no restating the question, no "As an AI".
- If a cause is unknown, write "unknown" rather than guessing.
"""


# --- Hard constraint: the shape is guaranteed by the schema ----------------
class Triage(BaseModel):
    severity: Literal["sev1", "sev2", "sev3"]
    likely_cause: str = Field(description="'unknown' if not determinable")
    next_steps: list[str] = Field(min_length=2, max_length=4)
    owner_team: Literal["data", "platform", "app"]


def unconstrained(client: OpenAI) -> str:
    return client.responses.create(
        model=MODEL, instructions=NONE, input=QUESTION
    ).output_text.strip()


def soft_constrained(client: OpenAI) -> str:
    return client.responses.create(
        model=MODEL,
        instructions=SOFT,
        input=QUESTION,
        temperature=0,
        max_output_tokens=200,  # a ceiling, not a style
    ).output_text.strip()


def hard_constrained(client: OpenAI, attempts: int = 2) -> Triage:
    """`responses.parse` enforces the JSON Schema; we still validate business rules."""
    last_error = ""
    for attempt in range(attempts):
        res = client.responses.parse(
            model=MODEL,
            instructions=SOFT + last_error,
            input=QUESTION,
            text_format=Triage,
            temperature=0,
        )
        triage = res.output_parsed
        assert triage is not None
        # Business rule the schema cannot express:
        if triage.severity == "sev1" and triage.likely_cause == "unknown":
            last_error = "\n# Correction\nsev1 requires a concrete likely_cause."
            print(f"  retry {attempt + 1}: business rule violated")
            continue
        return triage
    raise ValidationError.from_exception_data("Triage", [])


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI()

    print("=" * 70 + "\n1. NO CONSTRAINTS\n" + unconstrained(client))
    print("=" * 70 + "\n2. SOFT CONSTRAINTS (prompt only)\n" + soft_constrained(client))
    print("=" * 70 + "\n3. HARD CONSTRAINTS (schema-enforced)")
    triage = hard_constrained(client)
    print(triage.model_dump_json(indent=2))
    print(f"\ntype-safe access: triage.severity == {triage.severity!r}")


if __name__ == "__main__":
    main()
