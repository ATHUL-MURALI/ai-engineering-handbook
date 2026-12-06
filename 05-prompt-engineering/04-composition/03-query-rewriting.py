"""Query rewriting: contextualise, normalise, expand, HyDE -- and what each does
to retrieval quality.

Run:  python 03-query-rewriting.py
Needs: OPENAI_API_KEY
"""

import os

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()

FAST = "gpt-4.1-mini"
EMBED = "text-embedding-3-small"

# A tiny "document store".
DOCS = [
    "Data residency: EU customers' data is stored in eu-central-1 and never leaves the EU.",
    "Data residency: US customers' data is stored in us-east-1.",
    "Refunds: annual plans are refundable pro-rata within 30 days of renewal.",
    "Refunds: monthly plans are not refundable once the period has started.",
    "Login troubleshooting: clear cookies, then reset the password from /forgot.",
    "Kubernetes: a pod killed with OOMKilled exceeded its memory limit; raise limits.resources.",
]

HISTORY = [
    ("user", "Where is our data stored?"),
    ("assistant", "By default in us-east-1 for US customers."),
    ("user", "and the EU one?"),  # <- meaningless as a standalone search query
]


class Rewrite(BaseModel):
    standalone_query: str = Field(
        description="One self-contained search query. Resolve all pronouns and "
        "references using the conversation. Do not add entities not implied by it."
    )
    changed: bool = Field(description="False if the original was already standalone.")


CONTEXTUALISE = """You rewrite the latest user message into a standalone search query.

Rules:
- Resolve pronouns and elliptical references using the conversation.
- Do NOT answer the question.
- Do NOT invent specific entities, article numbers or product names.
- If the latest message already stands alone, return it unchanged and changed=false.
"""

EXPAND = """Add 3-6 domain keywords that a document answering this query would
contain. Keep the original wording intact and append the keywords.
Output the expanded query only, one line."""

HYDE = """Write a short, confident paragraph (max 60 words) that would answer this
question if it appeared in the product documentation. It does not need to be true;
it is used as a search probe. Output the paragraph only."""


def embed(client: OpenAI, texts: list[str]) -> np.ndarray:
    res = client.embeddings.create(model=EMBED, input=texts)
    return np.array([d.embedding for d in res.data])  # already L2-normalised


def retrieve(client: OpenAI, query: str, k: int = 2) -> list[tuple[float, str]]:
    doc_vecs = embed(client, DOCS)
    q = embed(client, [query])[0]
    scores = doc_vecs @ q
    top = np.argsort(-scores)[:k]
    return [(float(scores[i]), DOCS[i]) for i in top]


def show(label: str, results: list[tuple[float, str]]) -> None:
    print(f"  {label}")
    for score, doc in results:
        print(f"     {score:.3f}  {doc[:72]}")


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI()
    convo = "\n".join(f"{role}: {text}" for role, text in HISTORY)
    raw = HISTORY[-1][1]

    # ---- 1. contextualisation ------------------------------------------------
    print("=" * 70 + "\n1. CONTEXTUALISATION")
    rw = client.responses.parse(
        model=FAST,
        instructions=CONTEXTUALISE,
        input=f"<conversation>\n{convo}\n</conversation>",
        text_format=Rewrite,
        temperature=0,
    ).output_parsed
    print(f"  raw      : {raw!r}")
    print(f"  rewritten: {rw.standalone_query!r} (changed={rw.changed})")
    show("retrieval with RAW query:", retrieve(client, raw))
    show("retrieval with REWRITE:", retrieve(client, rw.standalone_query))

    # ---- 2. skip the rewrite when it isn't needed ----------------------------
    print("=" * 70 + "\n2. NO-OP DETECTION (saves a call on most turns)")
    already = client.responses.parse(
        model=FAST,
        instructions=CONTEXTUALISE,
        input="<conversation>\nuser: How do refunds work on annual plans?\n</conversation>",
        text_format=Rewrite,
        temperature=0,
    ).output_parsed
    print(f"  changed={already.changed} -> {already.standalone_query!r}")

    # ---- 3. expansion ------------------------------------------------------
    print("=" * 70 + "\n3. EXPANSION (add terms, never replace them)")
    messy = "k8s oom"
    expanded = client.responses.create(
        model=FAST, instructions=EXPAND, input=messy, temperature=0
    ).output_text.strip()
    print(f"  {messy!r} -> {expanded!r}")
    show("raw:", retrieve(client, messy, k=1))
    show("expanded:", retrieve(client, expanded, k=1))

    # ---- 4. HyDE -----------------------------------------------------------
    print("=" * 70 + "\n4. HyDE (search with a hypothetical answer)")
    question = "can I get money back if I cancel my yearly subscription?"
    hypo = client.responses.create(
        model=FAST, instructions=HYDE, input=question, temperature=0.3
    ).output_text.strip()
    print(f"  hypothetical: {hypo[:100]}...")
    show("question:", retrieve(client, question, k=1))
    show("HyDE probe:", retrieve(client, hypo, k=1))


if __name__ == "__main__":
    main()
