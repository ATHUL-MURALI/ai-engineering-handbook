"""Prompt optimization: a minimal eval harness comparing three prompt variants.

Run:  python 01-prompt-optimization.py
Needs: OPENAI_API_KEY
"""

import asyncio
import os
import time
from collections import Counter
from typing import Literal

from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel

load_dotenv()

MODEL = "gpt-4.1-mini"
# Prices per 1M tokens (check current provider pricing; used here for the shape).
PRICE_IN, PRICE_OUT = 0.40, 1.60

Label = Literal["billing", "bug", "feature_request", "howto", "unknown"]


class Prediction(BaseModel):
    label: Label


# --- the eval set: easy, typical, and nasty cases -------------------------
EVAL_SET: list[tuple[str, Label]] = [
    ("I was charged twice this month", "billing"),
    ("Please refund my last invoice", "billing"),
    ("The export button spins forever", "bug"),
    ("Dark mode is unreadable on iOS", "bug"),
    ("Can you add Okta SSO?", "feature_request"),
    ("Any plan to support webhooks?", "feature_request"),
    ("Where do I find my invoice?", "howto"),
    ("How do I invite a teammate?", "howto"),
    # nasty ones - these are where prompt variants separate
    ("I can't find the button to change my plan", "howto"),
    ("Billing page throws a 500 error", "bug"),
    ("wat", "unknown"),
    ("Following up on my previous message", "unknown"),
]

V1 = "Classify the support ticket. Reply with one label."

V2 = """Classify the support ticket into exactly one label.

Labels:
- billing: money already charged, invoices, refunds, plan cost.
- bug: something in the product behaves incorrectly or errors.
- feature_request: asks for something the product does not do yet.
- howto: asks how to accomplish something the product already supports.
- unknown: not enough information to decide.

If two labels fit, choose the one describing what the customer wants fixed.
"""

V3 = (
    V2
    + """
Examples:
"I can't find where to cancel"           -> howto
"The billing page returns a 500"         -> bug
"Charge appeared twice on my card"       -> billing
"Please support SAML"                    -> feature_request
"any update?"                            -> unknown
"""
)

VARIANTS = {"v1-bare": V1, "v2-definitions": V2, "v3-defs+examples": V3}


async def predict(client: AsyncOpenAI, system: str, text: str) -> tuple[Label, int, int]:
    res = await client.responses.parse(
        model=MODEL,
        instructions=system,
        input=f"<ticket>{text}</ticket>",
        text_format=Prediction,
        temperature=0,
    )
    u = res.usage
    return res.output_parsed.label, u.input_tokens, u.output_tokens


async def evaluate(client: AsyncOpenAI, name: str, system: str) -> None:
    t0 = time.perf_counter()
    results = await asyncio.gather(*(predict(client, system, t) for t, _ in EVAL_SET))
    elapsed = time.perf_counter() - t0

    correct = 0
    errors: list[str] = []
    per_class: Counter[str] = Counter()
    tokens_in = tokens_out = 0
    for (text, expected), (got, ti, to) in zip(EVAL_SET, results, strict=True):
        tokens_in += ti
        tokens_out += to
        if got == expected:
            correct += 1
            per_class[expected] += 1
        else:
            errors.append(f"      {text[:38]:<40} expected={expected} got={got}")

    cost = (tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1_000_000
    print(f"  {name:<18} acc={correct}/{len(EVAL_SET)} "
          f"({correct / len(EVAL_SET):.0%})  "
          f"cost=${cost:.5f}  wall={elapsed:.1f}s  in={tokens_in} out={tokens_out}")
    for e in errors:
        print(e)


async def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = AsyncOpenAI()
    print(f"Eval set: {len(EVAL_SET)} cases\n" + "=" * 70)
    for name, system in VARIANTS.items():
        await evaluate(client, name, system)
    print("=" * 70)
    print("Change ONE thing at a time. Keep the winner. Add every prod failure here.")


if __name__ == "__main__":
    asyncio.run(main())
