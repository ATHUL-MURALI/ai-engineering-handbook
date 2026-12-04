"""Structured prompting: prose prompt vs sectioned prompt on the same task.

Run:  python 01-structured-prompting.py
Needs: OPENAI_API_KEY
"""

import os
import textwrap

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

CONTRACT = """
SERVICES AGREEMENT (excerpt)
3.1 The Client shall pay EUR 48,000 annually, invoiced quarterly.
3.2 Invoices are payable within thirty (30) days of receipt.
3.3 Amounts unpaid after the due date accrue interest at 1.5% per month.
7.0 Either party may terminate with 60 days written notice.
"""

# --- A: prose. Everything crammed into one paragraph. ----------------------
PROSE = (
    "You are a contract analyst, please read the contract and pull out the payment "
    "terms including how much, what currency, when it is due and any late fee, and "
    "give it back as JSON, use null if something is missing and don't guess."
)

# --- B: structured. Same information, organised. ---------------------------
STRUCTURED = textwrap.dedent("""
    # Role
    You are a contract analyst.

    # Task
    Extract the payment terms from one contract excerpt.

    # Steps
    1. Locate the payment clause(s).
    2. Extract: amount, currency, billing_frequency, due_days, late_fee_monthly_pct.
    3. For any field not stated in the text, output null. Never infer.
    4. Re-read the excerpt once and confirm every extracted value appears literally.

    # Rules
    - currency: 3-letter ISO code (e.g. EUR).
    - amount: number only, no separators.
    - due_days: integer days from invoice receipt.
    - late_fee_monthly_pct: number, percent per month.

    # Output
    JSON only, no markdown fences, no commentary:
    {"amount": number|null, "currency": string|null, "billing_frequency": string|null,
     "due_days": integer|null, "late_fee_monthly_pct": number|null}
""").strip()


def run(client: OpenAI, system: str) -> str:
    return client.responses.create(
        model="gpt-4.1-mini",
        instructions=system,
        input=f"<contract>\n{CONTRACT.strip()}\n</contract>",
        temperature=0,
    ).output_text.strip()


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI()
    for label, system in [("PROSE PROMPT", PROSE), ("STRUCTURED PROMPT", STRUCTURED)]:
        print("=" * 70)
        print(label)
        print(run(client, system))


if __name__ == "__main__":
    main()
