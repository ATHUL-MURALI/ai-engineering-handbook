"""Hugging Face Inference: router chat, embeddings, zero-shot classification,
reranking -- plus the free local alternative.

Run:  python 06-hugging-face-inference.py
Needs: HF_TOKEN for the hosted parts. The local part needs no key.
"""

import os

from dotenv import load_dotenv

load_dotenv()

CHAT_MODEL = "meta-llama/Llama-3.3-70B-Instruct"
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
NLI_MODEL = "facebook/bart-large-mnli"


def chat_via_router() -> None:
    from huggingface_hub import InferenceClient

    client = InferenceClient(api_key=os.environ["HF_TOKEN"])
    out = client.chat_completion(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": "You are terse."},
            {"role": "user", "content": "Explain database indexing in 2 sentences."},
        ],
        max_tokens=200,
        temperature=0.3,
    )
    print(" ", out.choices[0].message.content.strip()[:220])


def chat_via_openai_sdk() -> None:
    """HF's router is OpenAI-compatible too."""
    from openai import OpenAI

    client = OpenAI(
        base_url="https://router.huggingface.co/v1",
        api_key=os.environ["HF_TOKEN"],
        timeout=60.0,
    )
    res = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": "One sentence: what is an LPU?"}],
        max_tokens=100,
    )
    print(" ", res.choices[0].message.content.strip()[:200])


def embeddings_hosted() -> None:
    from huggingface_hub import InferenceClient

    client = InferenceClient(api_key=os.environ["HF_TOKEN"])
    vec = client.feature_extraction("Postgres supports vector search via pgvector.",
                                    model=EMBED_MODEL)
    print(f"  vector shape: {getattr(vec, 'shape', len(vec))}")


def zero_shot_classification() -> None:
    """A specialised NLI model doing classification with arbitrary labels -
    far cheaper than an LLM for high-volume tagging."""
    from huggingface_hub import InferenceClient

    client = InferenceClient(api_key=os.environ["HF_TOKEN"])
    out = client.zero_shot_classification(
        "My card was charged twice for the same invoice.",
        candidate_labels=["billing", "bug", "feature request", "how-to"],
        model=NLI_MODEL,
    )
    for item in out[:3]:
        print(f"  {item.label:<16} {item.score:.3f}")


def reranking_hosted() -> None:
    """Cross-encoder reranking: the biggest single quality win in RAG."""
    from huggingface_hub import InferenceClient

    client = InferenceClient(api_key=os.environ["HF_TOKEN"])
    query = "How do I enable vector search in Postgres?"
    docs = [
        "Install the pgvector extension and CREATE EXTENSION vector;",
        "Postgres supports JSONB indexing with GIN indexes.",
        "Vector similarity search uses the <=> operator in pgvector.",
    ]
    out = client.text_ranking(query=query, texts=docs, model=RERANK_MODEL)
    for item in out:
        idx = item.get("index") if isinstance(item, dict) else item.index
        score = item.get("score") if isinstance(item, dict) else item.score
        print(f"  {score:+.3f}  {docs[idx][:60]}")


def local_no_key() -> None:
    """Same family of models, on your machine, no API key, no cost."""
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("all-MiniLM-L6-v2")
    vecs = model.encode(
        ["pgvector adds vector search to Postgres", "cats are small mammals"],
        normalize_embeddings=True,
    )
    print(f"  local embedding dim: {vecs.shape[1]}")
    print(f"  cosine similarity between the two: {float(vecs[0] @ vecs[1]):.3f}")


def main() -> None:
    sections = [
        ("1. CHAT VIA INFERENCE PROVIDERS", chat_via_router, True),
        ("2. SAME, VIA THE OPENAI SDK", chat_via_openai_sdk, True),
        ("3. EMBEDDINGS (feature_extraction)", embeddings_hosted, True),
        ("4. ZERO-SHOT CLASSIFICATION", zero_shot_classification, True),
        ("5. CROSS-ENCODER RERANKING", reranking_hosted, True),
        ("6. LOCAL, NO API KEY", local_no_key, False),
    ]
    for title, fn, needs_token in sections:
        print("=" * 70 + f"\n{title}")
        if needs_token and not os.getenv("HF_TOKEN"):
            print("  (skipped - set HF_TOKEN in .env)")
            continue
        try:
            fn()
        except Exception as exc:
            print(f"  failed: {type(exc).__name__}: {str(exc)[:160]}")
            print("  (503 'loading' = cold start; retry with backoff)")


if __name__ == "__main__":
    main()
