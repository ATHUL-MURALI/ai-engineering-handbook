"""Structured outputs: ask-nicely vs JSON mode vs schema-enforced parse.

Run:  python 04-structured-outputs.py
Needs: OPENAI_API_KEY   (ANTHROPIC_API_KEY optional for the bonus section)
"""

import json
import os
from datetime import date
from typing import Literal

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()

MODEL = "gpt-4.1-mini"

INVOICE_TEXT = """
NORTHWIND SUPPLIES  ***  INVOICE  ***
No. INV-2291      Date: 3 March 2026
Bill to: Acme GmbH
2 x Widget Pro ......... 1,200.00 EUR
1 x Support (annual) ... 3,400.00 EUR
VAT 19% ................   874.00 EUR
TOTAL DUE .............. 5,474.00 EUR
Payment terms: net 30
"""

SYSTEM = "You extract invoice data. Use only values present in the document."


# --------------------------------------------------------------------------
# The schema. Descriptions are read by the model - treat them as micro-prompts.
# --------------------------------------------------------------------------
class LineItem(BaseModel):
    description: str
    quantity: int
    amount: float = Field(description="line total, excluding VAT")


class Invoice(BaseModel):
    invoice_number: str
    issue_date: date = Field(description="ISO-8601")
    vendor: str
    customer: str
    currency: Literal["EUR", "USD", "GBP", "INR"]
    line_items: list[LineItem]
    vat_amount: float | None = Field(description="null if not stated")
    total: float
    payment_terms_days: int | None


def v1_ask_nicely(client: OpenAI) -> None:
    raw = client.responses.create(
        model=MODEL,
        instructions=SYSTEM + " Reply with JSON only.",
        input=INVOICE_TEXT,
        temperature=0,
    ).output_text
    print("raw:", raw[:120].replace("\n", " "), "...")
    try:
        json.loads(raw)
        print("-> parsed (this time). No guarantee of fields or shape.")
    except json.JSONDecodeError as exc:
        print(f"-> parse FAILED: {exc}")


def v2_json_mode(client: OpenAI) -> None:
    """Valid JSON guaranteed. Your fields are NOT guaranteed."""
    raw = client.responses.create(
        model=MODEL,
        instructions=SYSTEM + " Reply with a JSON object.",
        input=INVOICE_TEXT,
        text={"format": {"type": "json_object"}},
        temperature=0,
    ).output_text
    data = json.loads(raw)
    print("-> valid JSON, keys the model felt like using:", sorted(data)[:6])


def v3_structured(client: OpenAI) -> Invoice:
    """Valid JSON *matching your schema* guaranteed."""
    res = client.responses.parse(
        model=MODEL,
        instructions=SYSTEM,
        input=INVOICE_TEXT,
        text_format=Invoice,
        temperature=0,
    )
    invoice = res.output_parsed
    assert invoice is not None
    return invoice


def bonus_anthropic() -> None:
    """Anthropic's native structured output: messages.parse + a Pydantic model."""
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("(skipped - no ANTHROPIC_API_KEY)")
        return
    from anthropic import Anthropic

    client = Anthropic()
    msg = client.messages.parse(
        model="claude-opus-5",
        max_tokens=4000,
        system=SYSTEM,
        messages=[{"role": "user", "content": INVOICE_TEXT}],
        output_format=Invoice,  # <- Pydantic model, enforced by the decoder
    )
    print("anthropic ->", msg.parsed_output.invoice_number)


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI()
    print("=" * 70 + "\n1. ASK NICELY")
    v1_ask_nicely(client)
    print("=" * 70 + "\n2. JSON MODE")
    v2_json_mode(client)
    print("=" * 70 + "\n3. STRUCTURED OUTPUTS")
    invoice = v3_structured(client)
    print(invoice.model_dump_json(indent=2))
    print(f"\ntyped: {invoice.total} {invoice.currency}, {len(invoice.line_items)} lines")
    print("=" * 70 + "\n4. BONUS: same guarantee on Anthropic")
    bonus_anthropic()


if __name__ == "__main__":
    main()
