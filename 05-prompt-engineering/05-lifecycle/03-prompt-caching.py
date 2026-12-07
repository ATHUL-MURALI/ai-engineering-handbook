"""Prompt caching: measure cache hits, and watch a cache-busting prefix kill them.

Run:  python 03-prompt-caching.py
Needs: OPENAI_API_KEY and/or ANTHROPIC_API_KEY
"""

import os
import time
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

# A long, STABLE prefix. Caching needs >=1024 tokens to kick in, so we pad it
# with realistic repeated policy text.
POLICY_BLOCK = "\n".join(
    f"Rule {i}: When a customer mentions topic {i}, respond using the "
    f"approved template T{i}, cite the policy id P-{i:04d}, and never promise "
    f"a delivery date. Escalate to tier 2 if the customer is on the enterprise "
    f"plan and the issue has been open for more than {i} days."
    for i in range(1, 90)
)

STABLE_SYSTEM = (
    "You are a support assistant. Follow the policy rules exactly.\n\n"
    "# Policy\n" + POLICY_BLOCK + "\n\n"
    "# Output\nOne short paragraph."
)

QUESTIONS = [
    "A free-plan customer says their export is stuck. What do I do?",
    "An enterprise customer has an issue open 12 days. What do I do?",
    "A customer asks when a fix will ship. What do I say?",
]


def openai_demo() -> None:
    from openai import OpenAI

    client = OpenAI()
    print("=" * 70 + "\nOPENAI (automatic prefix caching)")

    for i, q in enumerate(QUESTIONS, 1):
        t0 = time.perf_counter()
        res = client.responses.create(
            model="gpt-4.1-mini",
            instructions=STABLE_SYSTEM,  # identical every call -> cacheable prefix
            input=q,
            temperature=0,
            # Routes same-session requests to the same cache shard.
            prompt_cache_key="support-assistant-v3",
        )
        cached = res.usage.input_tokens_details.cached_tokens
        print(f"  call {i}: input={res.usage.input_tokens:>5}  "
              f"cached={cached:>5}  hit={cached / max(res.usage.input_tokens, 1):.0%}  "
              f"{time.perf_counter() - t0:.2f}s")

    print("\n  now with a timestamp at the TOP of the system prompt (cache buster):")
    for i in range(1, 3):
        busted = f"Request generated at {datetime.now().isoformat()}\n" + STABLE_SYSTEM
        res = client.responses.create(
            model="gpt-4.1-mini", instructions=busted, input=QUESTIONS[0], temperature=0
        )
        cached = res.usage.input_tokens_details.cached_tokens
        print(f"  call {i}: input={res.usage.input_tokens:>5}  cached={cached:>5}"
              f"  <- volatile prefix destroys the hit")


def anthropic_demo() -> None:
    from anthropic import Anthropic

    client = Anthropic()
    print("=" * 70 + "\nANTHROPIC (explicit cache_control breakpoints)")

    for i, q in enumerate(QUESTIONS, 1):
        t0 = time.perf_counter()
        msg = client.messages.create(
            model="claude-opus-5",
            max_tokens=300,
            system=[
                {
                    "type": "text",
                    "text": STABLE_SYSTEM,
                    # Everything up to here is cached for ~5 minutes.
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": q}],
        )
        u = msg.usage
        print(f"  call {i}: input={u.input_tokens:>4} "
              f"cache_write={u.cache_creation_input_tokens:>5} "
              f"cache_read={u.cache_read_input_tokens:>5}  "
              f"{time.perf_counter() - t0:.2f}s")

    print("  (call 1 writes the cache, calls 2-3 read it at ~10% of input price)")


def main() -> None:
    approx_tokens = len(STABLE_SYSTEM) // 4
    print(f"Stable prefix is roughly {approx_tokens} tokens.\n")

    if os.getenv("OPENAI_API_KEY"):
        openai_demo()
    else:
        print("(skipping OpenAI - no key)")

    if os.getenv("ANTHROPIC_API_KEY"):
        anthropic_demo()
    else:
        print("(skipping Anthropic - no key)")

    print("=" * 70)
    print("Takeaway: stable content first, volatile content last. Always.")


if __name__ == "__main__":
    main()
