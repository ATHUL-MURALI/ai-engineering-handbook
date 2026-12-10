"""Google Gemini API with the modern google-genai SDK.

Run:  python 04-google-gemini-api.py
Needs: GOOGLE_API_KEY   (pip install google-genai)
"""

import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv()

FLASH = "gemini-3.8-flash"


def basic(client: genai.Client) -> None:
    res = client.models.generate_content(
        model=FLASH,
        contents="Explain a B-tree index in two lines.",
        config=types.GenerateContentConfig(
            system_instruction="You are terse. No preamble.",  # not a message
            temperature=0.3,
            max_output_tokens=200,
        ),
    )
    # Always check the finish reason before reading .text
    cand = res.candidates[0]
    print(f"  finish_reason={cand.finish_reason}")
    print(" ", (res.text or "(blocked)").strip())
    u = res.usage_metadata
    print(f"  usage: prompt={u.prompt_token_count} out={u.candidates_token_count} "
          f"total={u.total_token_count}")


def multi_turn(client: genai.Client) -> None:
    """Roles are 'user' and 'model' -- NOT 'assistant'."""
    res = client.models.generate_content(
        model=FLASH,
        contents=[
            types.Content(role="user", parts=[types.Part(text="My db is Postgres.")]),
            types.Content(role="model", parts=[types.Part(text="Noted.")]),
            types.Content(role="user", parts=[types.Part(text="Which db did I say?")]),
        ],
    )
    print(" ", (res.text or "").strip())


class Release(BaseModel):
    version: str
    features: list[str]
    breaking_changes: list[str]


def structured(client: genai.Client) -> None:
    res = client.models.generate_content(
        model=FLASH,
        contents="v3.2 ships hybrid search and reranking, and drops Python 3.10.",
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Release,  # a Pydantic model, directly
            temperature=0,
        ),
    )
    release: Release = res.parsed  # already an instance
    print(" ", release.model_dump())


def thinking_budget(client: genai.Client) -> None:
    """Set 0 to disable thinking entirely (faster, cheaper)."""
    for budget in (0, 1024):
        res = client.models.generate_content(
            model=FLASH,
            contents="A train leaves at 14:10 at 90km/h; another at 14:40 at 120km/h. "
                     "When does the second catch up? Answer with a time only.",
            config=types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(thinking_budget=budget),
                temperature=0,
            ),
        )
        thoughts = res.usage_metadata.thoughts_token_count or 0
        print(f"  budget={budget:<5} thinking_tokens={thoughts:<5} -> "
              f"{(res.text or '').strip()[:60]}")


def streaming(client: genai.Client) -> None:
    print("  ", end="", flush=True)
    for chunk in client.models.generate_content_stream(
        model=FLASH, contents="Count 1 to 10, space separated."
    ):
        print(chunk.text or "", end="", flush=True)
    print()


def safety_settings(client: genai.Client) -> None:
    """Gemini's filters are tunable per category. Log blocks; don't ignore them."""
    res = client.models.generate_content(
        model=FLASH,
        contents="Write a tense argument between two colleagues about a missed deadline.",
        config=types.GenerateContentConfig(
            safety_settings=[
                types.SafetySetting(
                    category=types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                    threshold=types.HarmBlockThreshold.BLOCK_ONLY_HIGH,
                ),
            ],
            max_output_tokens=150,
        ),
    )
    cand = res.candidates[0]
    print(f"  finish_reason={cand.finish_reason}")
    for rating in cand.safety_ratings or []:
        print(f"    {rating.category}: {rating.probability}")


def explicit_cache(client: genai.Client) -> None:
    """Gemini caching is EXPLICIT and billed by storage time. Clean up after."""
    big_doc = "\n".join(
        f"Clause {i}: the supplier shall deliver within {i % 30 + 1} days of order."
        for i in range(1, 1200)
    )
    try:
        cache = client.caches.create(
            model=FLASH,
            config=types.CreateCachedContentConfig(
                contents=[types.Content(role="user", parts=[types.Part(text=big_doc)])],
                system_instruction="You answer questions about this contract only.",
                ttl="120s",
            ),
        )
    except Exception as exc:  # minimum token counts apply, and vary by model
        print(f"  cache not created: {str(exc)[:120]}")
        return

    print(f"  cached {cache.usage_metadata.total_token_count} tokens as {cache.name}")
    res = client.models.generate_content(
        model=FLASH,
        contents="What does clause 42 say?",
        config=types.GenerateContentConfig(cached_content=cache.name),
    )
    print(" ", (res.text or "").strip()[:120])
    print(f"  cached tokens used: {res.usage_metadata.cached_content_token_count}")
    client.caches.delete(name=cache.name)
    print("  cache deleted (it is billed while it exists)")


def main() -> None:
    if not os.getenv("GOOGLE_API_KEY"):
        raise SystemExit("Set GOOGLE_API_KEY in .env first.")

    client = genai.Client()
    # Vertex AI instead of the Developer API:
    # client = genai.Client(vertexai=True, project="my-project", location="us-central1")

    for title, fn in [
        ("1. BASIC", basic),
        ("2. MULTI-TURN (role='model')", multi_turn),
        ("3. STRUCTURED OUTPUT", structured),
        ("4. THINKING BUDGET", thinking_budget),
        ("5. STREAMING", streaming),
        ("6. SAFETY SETTINGS", safety_settings),
        ("7. EXPLICIT CONTEXT CACHING", explicit_cache),
    ]:
        print("=" * 70 + f"\n{title}")
        try:
            fn(client)
        except Exception as exc:
            print(f"  section failed: {type(exc).__name__}: {str(exc)[:140]}")


if __name__ == "__main__":
    main()
