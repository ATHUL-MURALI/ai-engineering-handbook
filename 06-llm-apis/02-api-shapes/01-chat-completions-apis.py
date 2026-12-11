"""Chat Completions: the portable shape. History, finish_reason, logprobs,
n>1, and the same code against several providers.

Run:  python 01-chat-completions-apis.py
Needs: OPENAI_API_KEY (GROQ_API_KEY / HF_TOKEN optional for the portability demo)
"""

import math
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = "gpt-4.1-mini"


def multi_turn(client: OpenAI) -> None:
    """The model has no memory. You resend the whole list every call."""
    messages: list[dict] = [
        {"role": "system", "content": "You are terse."},
        {"role": "user", "content": "My favourite database is Postgres."},
    ]
    first = client.chat.completions.create(model=MODEL, messages=messages, max_tokens=60)
    reply = first.choices[0].message.content
    print("  assistant:", reply.strip())

    # append the assistant turn yourself, then ask again
    messages.append({"role": "assistant", "content": reply})
    messages.append({"role": "user", "content": "Which one did I name?"})
    second = client.chat.completions.create(model=MODEL, messages=messages, max_tokens=60)
    print("  assistant:", second.choices[0].message.content.strip())
    print(f"  input tokens grew: {first.usage.prompt_tokens} -> "
          f"{second.usage.prompt_tokens}")


def finish_reasons(client: OpenAI) -> None:
    """finish_reason == 'length' means TRUNCATED. Never parse that as JSON."""
    res = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "List 30 database index types as JSON."}],
        max_tokens=30,  # deliberately too small
        response_format={"type": "json_object"},
    )
    choice = res.choices[0]
    print(f"  finish_reason={choice.finish_reason}")
    print(f"  content (truncated JSON): {choice.message.content[:70]!r}")
    if choice.finish_reason == "length":
        print("  -> retry with a larger cap, or paginate the output")


def logprobs_confidence(client: OpenAI) -> None:
    """Token probabilities give you a real confidence number for classification."""
    res = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "Reply with exactly one word: yes or no."},
            {"role": "user", "content": "Is 'my card was charged twice' a billing issue?"},
        ],
        max_tokens=3,
        temperature=0,
        logprobs=True,
        top_logprobs=3,
    )
    print("  answer:", res.choices[0].message.content.strip())
    for token_info in res.choices[0].logprobs.content[:1]:
        print(f"  token {token_info.token!r} alternatives:")
        for alt in token_info.top_logprobs:
            print(f"     {alt.token!r:<10} p={math.exp(alt.logprob):.4f}")


def sample_n(client: OpenAI) -> None:
    """n>1 returns several completions in one call. Cost is n x output tokens."""
    res = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "Name one cause of slow SQL. 5 words max."}],
        n=3,
        temperature=1.0,
        max_tokens=30,
    )
    for i, choice in enumerate(res.choices, 1):
        print(f"  {i}. {choice.message.content.strip()}")
    print(f"  output tokens for all three: {res.usage.completion_tokens}")


def portability() -> None:
    """One function, many providers - because they all speak this shape."""
    targets: list[tuple[str, str, str | None, str]] = [
        ("openai", "https://api.openai.com/v1", os.getenv("OPENAI_API_KEY"), MODEL),
        ("groq", "https://api.groq.com/openai/v1", os.getenv("GROQ_API_KEY"),
         "llama-3.1-8b-instant"),
        ("hf-router", "https://router.huggingface.co/v1", os.getenv("HF_TOKEN"),
         "meta-llama/Llama-3.3-70B-Instruct"),
    ]
    for name, base_url, key, model in targets:
        if not key:
            print(f"  {name:<10} (skipped - no key)")
            continue
        try:
            client = OpenAI(base_url=base_url, api_key=key, timeout=45.0)
            res = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Reply with the single word: ready"}],
                max_tokens=10,
            )
            print(f"  {name:<10} {model:<38} -> "
                  f"{res.choices[0].message.content.strip()[:20]!r}")
        except Exception as exc:
            print(f"  {name:<10} failed: {type(exc).__name__}: {str(exc)[:70]}")


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI(timeout=30.0, max_retries=3)
    for title, fn in [
        ("1. MULTI-TURN (you own the history)", lambda: multi_turn(client)),
        ("2. FINISH REASONS", lambda: finish_reasons(client)),
        ("3. LOGPROBS AS CONFIDENCE", lambda: logprobs_confidence(client)),
        ("4. n > 1", lambda: sample_n(client)),
        ("5. PORTABILITY - SAME CODE, 3 PROVIDERS", portability),
    ]:
        print("=" * 70 + f"\n{title}")
        fn()


if __name__ == "__main__":
    main()
