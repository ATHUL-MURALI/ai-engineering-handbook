"""Pydantic structured outputs with a validate-and-retry loop.

Run:  python 06-pydantic-structured-outputs.py
Needs: OPENAI_API_KEY
"""

import os
from datetime import date
from typing import Annotated, Literal

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

load_dotenv()

MODEL = "gpt-4.1-mini"

# Deliberately inconsistent: the printed total does not match the line items.
INVOICE = """
NORTHWIND SUPPLIES - Invoice INV-2291 - 3 March 2026
Bill to: Acme GmbH
2 x Widget Pro ......... 1200.00 eur
1 x Support (annual) ... 3400.00 eur
TOTAL DUE .............. 9999.00 eur
Terms: net 30
"""

Currency = Annotated[str, StringConstraints(min_length=3, max_length=3)]


class LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(description="Item name as printed.")
    quantity: int
    amount: float = Field(description="Line total excluding VAT.")


class Invoice(BaseModel):
    """Extracted invoice. Field descriptions are read by the model."""

    model_config = ConfigDict(extra="forbid")

    invoice_number: str = Field(description="Identifier as printed, e.g. INV-1234.")
    issue_date: date = Field(description="ISO-8601 date.")
    vendor: str
    customer: str
    currency: Currency = Field(description="3-letter ISO code, uppercase.")
    line_items: list[LineItem]
    total: float = Field(description="Grand total exactly as printed.")
    payment_terms_days: int | None = Field(description="null if not stated.")
    status: Literal["consistent", "inconsistent"] = Field(
        description="'inconsistent' if the printed total does not equal the sum of lines."
    )

    # value cleanup
    @field_validator("currency")
    @classmethod
    def normalise_currency(cls, v: str) -> str:
        return v.upper()

    # cross-field business rule -> cannot live in JSON Schema
    @model_validator(mode="after")
    def totals_must_agree_with_status(self) -> "Invoice":
        line_sum = sum(li.amount for li in self.line_items)
        mismatch = abs(line_sum - self.total) > 0.01
        if mismatch and self.status != "inconsistent":
            raise ValueError(
                f"line items sum to {line_sum} but total is {self.total}; "
                "status must be 'inconsistent'"
            )
        return self


SYSTEM = (
    "You extract invoice data. Use only values printed in the document. "
    "Never recompute or correct numbers."
)


def extract(client: OpenAI, text: str, max_attempts: int = 3) -> Invoice:
    correction = ""
    for attempt in range(1, max_attempts + 1):
        try:
            # The SDK guarantees the *shape*; our validators check the *values*,
            # and they raise right here inside .parse().
            res = client.responses.parse(
                model=MODEL,
                instructions=SYSTEM + correction,
                input=text,
                text_format=Invoice,
                temperature=0,
            )
            invoice = res.output_parsed
            assert invoice is not None
            print(f"  attempt {attempt}: valid")
            return invoice
        except ValidationError as exc:
            print(f"  attempt {attempt}: invalid -> {exc.errors()[0]['msg']}")
            correction = f"\n\n# Correction\nYour previous output was rejected:\n{exc}"
    raise RuntimeError("could not get a valid extraction")


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI()
    invoice = extract(client, INVOICE)
    print("\n" + invoice.model_dump_json(indent=2))
    print(f"\ntyped access: {invoice.currency} {invoice.total} -> {invoice.status}")


if __name__ == "__main__":
    main()
