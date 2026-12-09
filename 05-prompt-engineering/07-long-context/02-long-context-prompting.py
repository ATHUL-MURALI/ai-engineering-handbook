"""Long-context prompting: needle position test, evidence-first, and map-reduce.

Run:  python 02-long-context-prompting.py
Needs: OPENAI_API_KEY
"""

import asyncio
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

load_dotenv()

MODEL = "gpt-4.1-mini"

# --- build a haystack of plausible-but-irrelevant policy paragraphs --------
FILLER = [
    f"Section {i}. Standard operating note {i}: teams must record the change window "
    f"in the CAB calendar at least {i % 7 + 1} business days ahead, attach the "
    f"rollback plan, and notify the duty manager for region R-{i % 5}."
    for i in range(1, 220)
]

NEEDLE = ("Section 999. Exception: purchase orders above EUR 250,000 require "
          "counter-signature by the Group CFO, not the regional director.")

QUESTION = "Who must counter-sign purchase orders above EUR 250,000?"

BASIC = "Answer the question using only the document. Answer in one sentence."

EVIDENCE_FIRST = """Answer using only the document.

Steps:
1. Under "Evidence:", quote verbatim the sentence(s) you will rely on, with their
   section numbers.
2. Under "Answer:", give one sentence.
If no sentence supports an answer, write "Answer: not stated".
"""


def haystack(position: str) -> str:
    """Place the needle at the start, middle or end of the document."""
    parts = FILLER.copy()
    index = {"start": 0, "middle": len(parts) // 2, "end": len(parts)}[position]
    parts.insert(index, NEEDLE)
    return "\n".join(parts)


async def ask(client: AsyncOpenAI, system: str, doc: str, question: str) -> tuple[str, int]:
    res = await client.responses.create(
        model=MODEL,
        instructions=system,  # instructions FIRST
        input=f"<document>\n{doc}\n</document>\n\n<question>{question}</question>",
        temperature=0,
    )
    return res.output_text.strip(), res.usage.input_tokens


def found(answer: str) -> bool:
    return "cfo" in answer.lower()


# --- map-reduce: exhaustive extraction that a single pass would miss -------
class Finding(BaseModel):
    section: str
    rule: str = Field(description="Max 20 words.")


class Findings(BaseModel):
    findings: list[Finding]


MAP_SYSTEM = ("From this fragment, list every rule that mentions a monetary "
              "threshold or an approval authority. Empty list if none.")


async def map_reduce(client: AsyncOpenAI, doc: str, chunk_lines: int = 40) -> list[Finding]:
    lines = doc.split("\n")
    chunks = ["\n".join(lines[i:i + chunk_lines]) for i in range(0, len(lines), chunk_lines)]

    async def one(chunk: str) -> list[Finding]:
        res = await client.responses.parse(
            model=MODEL, instructions=MAP_SYSTEM, input=chunk,
            text_format=Findings, temperature=0,
        )
        return res.output_parsed.findings

    per_chunk = await asyncio.gather(*(one(c) for c in chunks))
    print(f"  mapped {len(chunks)} chunks in parallel")
    # reduce: dedupe by section
    seen: dict[str, Finding] = {}
    for group in per_chunk:
        for f in group:
            seen.setdefault(f.section, f)
    return list(seen.values())


async def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = AsyncOpenAI()

    print("=" * 70)
    print("1. NEEDLE POSITION (same needle, same question, 3 positions)")
    for position in ("start", "middle", "end"):
        doc = haystack(position)
        answer, tokens = await ask(client, BASIC, doc, QUESTION)
        print(f"  {position:<7} input={tokens:>6}  found={found(answer)!s:<5} "
              f"| {answer[:70]}")

    print("=" * 70)
    print("2. EVIDENCE-FIRST on the hardest position (middle)")
    answer, tokens = await ask(client, EVIDENCE_FIRST, haystack("middle"), QUESTION)
    print(answer[:400])

    print("=" * 70)
    print("3. MAP-REDUCE for exhaustive extraction")
    findings = await map_reduce(client, haystack("middle"))
    print(f"  {len(findings)} distinct rules found; the exception clause is "
          f"{'present' if any('999' in f.section for f in findings) else 'MISSING'}")
    for f in findings[:5]:
        print(f"    {f.section}: {f.rule}")

    print("=" * 70)
    print("Takeaway: instructions first, question last, important docs at the edges,")
    print("and use map-reduce whenever the task must be exhaustive.")


if __name__ == "__main__":
    asyncio.run(main())
