"""Prompt chaining: extract -> assess -> draft -> polish, with typed hand-offs.

Run:  python 01-prompt-chaining.py
Needs: OPENAI_API_KEY
"""

import asyncio
import os
import time
from typing import Literal

from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

load_dotenv()

CHEAP = "gpt-4.1-mini"  # extraction / classification
STRONG = "gpt-4.1"  # drafting / judgement

CONTRACT = """
MASTER SERVICES AGREEMENT (excerpt)
2.1 Term: 36 months, auto-renewing unless cancelled 90 days before expiry.
3.1 Fees: EUR 48,000 per year, invoiced annually in advance, non-refundable.
5.4 Liability: Vendor's total liability capped at fees paid in the prior 3 months.
6.2 Data: Vendor may sub-process customer data in any jurisdiction.
9.1 Governing law: Delaware.
"""


# --- Step 1: extract (typed output = a clean hand-off) ---------------------
class Clause(BaseModel):
    ref: str = Field(description="Clause number as printed, e.g. 5.4")
    topic: Literal["term", "fees", "liability", "data", "law", "other"]
    summary: str = Field(description="Max 15 words, factual.")


class Extracted(BaseModel):
    clauses: list[Clause]


# --- Step 2: assess risk ---------------------------------------------------
class Risk(BaseModel):
    ref: str
    severity: Literal["low", "medium", "high"]
    why: str = Field(description="Max 20 words, from the customer's point of view.")
    ask: str = Field(description="The concrete change to request. One sentence.")


class Assessment(BaseModel):
    risks: list[Risk]
    overall: Literal["sign", "negotiate", "reject"]


async def step1_extract(client: AsyncOpenAI, contract: str) -> Extracted:
    res = await client.responses.parse(
        model=CHEAP,
        instructions="Extract every clause. Do not interpret or judge.",
        input=f"<contract>{contract}</contract>",
        text_format=Extracted,
        temperature=0,
    )
    return res.output_parsed


async def step2_assess(client: AsyncOpenAI, extracted: Extracted) -> Assessment:
    res = await client.responses.parse(
        model=STRONG,
        instructions=(
            "You are a customer-side contract reviewer. Flag clauses that are "
            "unfavourable to the customer. Ignore neutral clauses."
        ),
        input=extracted.model_dump_json(),  # data in, not prose
        text_format=Assessment,
        temperature=0.1,
    )
    return res.output_parsed


async def step3_draft(client: AsyncOpenAI, assessment: Assessment) -> str:
    res = await client.responses.create(
        model=STRONG,
        instructions=(
            "Write an email to the vendor's account manager requesting the changes. "
            "Warm but firm. Max 150 words. Bullet the asks. No greeting fluff."
        ),
        input=assessment.model_dump_json(),
        temperature=0.4,
    )
    return res.output_text.strip()


async def step4_polish(client: AsyncOpenAI, draft: str) -> str:
    res = await client.responses.create(
        model=CHEAP,
        instructions=(
            "Tighten this email. Remove hedging and filler. Keep every ask. "
            "Return the email only."
        ),
        input=draft,
        temperature=0,
    )
    return res.output_text.strip()


async def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = AsyncOpenAI()
    steps = []

    t0 = time.perf_counter()
    extracted = await step1_extract(client, CONTRACT)
    steps.append(("extract", time.perf_counter() - t0))
    print(f"[1] extracted {len(extracted.clauses)} clauses")

    t0 = time.perf_counter()
    assessment = await step2_assess(client, extracted)
    steps.append(("assess", time.perf_counter() - t0))
    print(f"[2] verdict={assessment.overall}, {len(assessment.risks)} risks")
    for r in assessment.risks:
        print(f"    {r.ref} [{r.severity}] {r.why}")

    t0 = time.perf_counter()
    draft = await step3_draft(client, assessment)
    steps.append(("draft", time.perf_counter() - t0))

    t0 = time.perf_counter()
    final = await step4_polish(client, draft)
    steps.append(("polish", time.perf_counter() - t0))

    print("\n" + "=" * 70 + "\nFINAL EMAIL\n" + final)
    print("\n" + "=" * 70)
    print("timings: " + ", ".join(f"{n}={s:.1f}s" for n, s in steps))
    print(f"total sequential: {sum(s for _, s in steps):.1f}s")

    # Parallel variant: steps 2a/2b are independent, so run them together.
    t0 = time.perf_counter()
    legal, commercial = await asyncio.gather(
        step2_assess(client, extracted), step2_assess(client, extracted)
    )
    print(f"two independent assessments in parallel: {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    asyncio.run(main())
