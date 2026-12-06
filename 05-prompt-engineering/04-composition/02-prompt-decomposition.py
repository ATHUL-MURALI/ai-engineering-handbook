"""Prompt decomposition: plan -> solve (parallel, dependency-aware) -> compose.

A tiny in-memory "company knowledge base" stands in for real tools/DB.

Run:  python 02-prompt-decomposition.py
Needs: OPENAI_API_KEY
"""

import asyncio
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

load_dotenv()

MODEL = "gpt-4.1-mini"
MAX_SUBQ = 5

QUESTION = (
    "Which of our EU enterprise customers churned last quarter, "
    "and what did they complain about most?"
)

# Pretend data source. In a real system these are SQL queries / API calls.
KNOWLEDGE_BASE = """
customers:
  acme-gmbh      region=EU  plan=enterprise  status=churned  churn_date=2026-05-12
  bluefin-ltd    region=EU  plan=enterprise  status=active
  cordoba-sa     region=EU  plan=enterprise  status=churned  churn_date=2026-06-02
  delta-inc      region=US  plan=enterprise  status=churned  churn_date=2026-04-20
  echo-oy        region=EU  plan=pro         status=churned  churn_date=2026-06-28

tickets:
  acme-gmbh    "bulk import drops rows"          theme=data_integrity
  acme-gmbh    "support replied after 5 days"    theme=support_latency
  cordoba-sa   "import silently loses records"   theme=data_integrity
  cordoba-sa   "no SSO with our IdP"             theme=missing_feature
  cordoba-sa   "ticket ignored for a week"       theme=support_latency
  delta-inc    "pricing too high"                theme=pricing

current_quarter: Q2 2026 (Apr 1 - Jun 30)
"""


class SubQuestion(BaseModel):
    id: int
    question: str = Field(description="Answerable with the knowledge base alone.")
    depends_on: list[int] = Field(description="ids that must be answered first; [] if none")


class Plan(BaseModel):
    subquestions: list[SubQuestion] = Field(max_length=MAX_SUBQ)


PLANNER = f"""You are a query planner.

Break the user's question into at most {MAX_SUBQ} sub-questions.

Rules:
- Each sub-question must be answerable from the knowledge base described as
  "customers" and "tickets" records.
- Mark dependencies: a sub-question that needs another's answer lists its id.
- Do not add sub-questions the user did not ask for.
"""

SOLVER = """You answer ONE narrow sub-question using only <kb>.
Answer in at most 2 lines. If the kb cannot answer it, say "not available"."""

COMPOSER = """You answer the ORIGINAL question using the sub-answers.

Rules:
- Use only the sub-answers. Do not add new facts.
- If sub-answers conflict or leave a gap, say so explicitly.
- Max 5 lines.
"""


async def plan(client: AsyncOpenAI, question: str) -> Plan:
    res = await client.responses.parse(
        model=MODEL, instructions=PLANNER, input=question, text_format=Plan, temperature=0
    )
    return res.output_parsed


async def solve(client: AsyncOpenAI, sq: SubQuestion, context: str) -> tuple[int, str]:
    res = await client.responses.create(
        model=MODEL,
        instructions=SOLVER,
        input=f"<kb>{KNOWLEDGE_BASE}</kb>\n{context}\n<subquestion>{sq.question}</subquestion>",
        temperature=0,
    )
    return sq.id, res.output_text.strip()


async def solve_all(client: AsyncOpenAI, p: Plan) -> dict[int, str]:
    """Run sub-questions in dependency waves; each wave runs in parallel."""
    answers: dict[int, str] = {}
    pending = list(p.subquestions)
    wave = 0
    while pending:
        ready = [sq for sq in pending if all(d in answers for d in sq.depends_on)]
        if not ready:  # circular dependency from the planner -> just run the rest
            ready = pending
        wave += 1
        context = "\n".join(f"<answer id='{i}'>{a}</answer>" for i, a in answers.items())
        print(f"  wave {wave}: solving {[sq.id for sq in ready]} in parallel")
        results = await asyncio.gather(*(solve(client, sq, context) for sq in ready))
        answers.update(dict(results))
        pending = [sq for sq in pending if sq not in ready]
    return answers


async def compose(client: AsyncOpenAI, question: str, answers: dict[int, str]) -> str:
    joined = "\n".join(f"<a id='{i}'>{t}</a>" for i, t in sorted(answers.items()))
    res = await client.responses.create(
        model=MODEL,
        instructions=COMPOSER,
        input=f"<question>{question}</question>\n<subanswers>\n{joined}\n</subanswers>",
        temperature=0.2,
    )
    return res.output_text.strip()


async def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = AsyncOpenAI()

    print("QUESTION:", QUESTION, "\n" + "=" * 70)
    p = await plan(client, QUESTION)
    print("PLAN")
    for sq in p.subquestions:
        dep = f" (needs {sq.depends_on})" if sq.depends_on else ""
        print(f"  {sq.id}. {sq.question}{dep}")

    print("\nSOLVE")
    answers = await solve_all(client, p)
    for i, a in sorted(answers.items()):
        print(f"  {i}: {a}")

    print("\n" + "=" * 70 + "\nFINAL ANSWER")
    print(await compose(client, QUESTION, answers))


if __name__ == "__main__":
    asyncio.run(main())
