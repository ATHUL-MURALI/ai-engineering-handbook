"""Groq: OpenAI-compatible, very fast. Speed comparison + tiered routing.

Run:  python 05-groq.py
Needs: GROQ_API_KEY  (OPENAI_API_KEY optional, for the speed comparison)
"""

import os
import time

from dotenv import load_dotenv

load_dotenv()

GROQ_MODEL = "llama-3.3-70b-versatile"  # pin ids: the catalogue changes
GROQ_FAST = "llama-3.1-8b-instant"
PROMPT = "Explain database indexing in exactly 4 sentences."


def via_groq_sdk() -> None:
    from groq import Groq

    client = Groq(timeout=30.0, max_retries=3)
    res = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are terse."},
            {"role": "user", "content": PROMPT},
        ],
        temperature=0.3,
        max_tokens=300,
    )
    print(" ", res.choices[0].message.content.strip()[:200])
    print(f"  usage: in={res.usage.prompt_tokens} out={res.usage.completion_tokens}")


def via_openai_sdk() -> None:
    """No new dependency: point the OpenAI client at Groq's compatible endpoint."""
    from openai import OpenAI

    client = OpenAI(
        base_url="https://api.groq.com/openai/v1",
        api_key=os.environ["GROQ_API_KEY"],
        timeout=30.0,
        max_retries=3,
    )
    res = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": PROMPT}],
        max_tokens=300,
    )
    print(" ", res.choices[0].message.content.strip()[:200])


def measure(label: str, fn) -> None:
    t0 = time.perf_counter()
    text, out_tokens = fn()
    elapsed = time.perf_counter() - t0
    tps = out_tokens / elapsed if elapsed else 0
    print(f"  {label:<28} {out_tokens:>4} tok in {elapsed:5.2f}s = {tps:6.1f} tok/s")


def speed_comparison() -> None:
    from openai import OpenAI

    groq = OpenAI(base_url="https://api.groq.com/openai/v1",
                  api_key=os.environ["GROQ_API_KEY"])

    def run_groq() -> tuple[str, int]:
        r = groq.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": "Write 150 words about indexing."}],
            max_tokens=400,
        )
        return r.choices[0].message.content, r.usage.completion_tokens

    measure(f"groq/{GROQ_MODEL}", run_groq)

    if os.getenv("OPENAI_API_KEY"):
        oai = OpenAI()

        def run_openai() -> tuple[str, int]:
            r = oai.responses.create(
                model="gpt-4.1-mini",
                input="Write 150 words about indexing.",
                max_output_tokens=400,
            )
            return r.output_text, r.usage.output_tokens

        measure("openai/gpt-4.1-mini", run_openai)


def tool_calling() -> None:
    from groq import Groq

    client = Groq()
    tools = [{
        "type": "function",
        "function": {
            "name": "get_ticket_status",
            "description": "Look up a support ticket.",
            "parameters": {
                "type": "object",
                "properties": {"ticket_id": {"type": "string"}},
                "required": ["ticket_id"],
            },
        },
    }]
    res = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": "What's the status of T-4412?"}],
        tools=tools,
        tool_choice="auto",
    )
    calls = res.choices[0].message.tool_calls or []
    for c in calls:
        print(f"  tool: {c.function.name}({c.function.arguments})")


# -------------------------------------------------------------------------
# The pattern that matters: route easy steps to fast/cheap, hard ones to strong.
# -------------------------------------------------------------------------
def route(task: str) -> tuple[str, str]:
    """Returns (provider, model) for a task kind."""
    easy = {"classify", "rewrite", "route", "extract", "guardrail"}
    if task in easy and os.getenv("GROQ_API_KEY"):
        return "groq", GROQ_FAST
    if os.getenv("OPENAI_API_KEY"):
        return "openai", "gpt-4.1"
    return "groq", GROQ_MODEL


def tiered_routing_demo() -> None:
    for task in ["classify", "rewrite", "final_answer", "hard_reasoning"]:
        provider, model = route(task)
        print(f"  {task:<16} -> {provider}/{model}")


def main() -> None:
    if not os.getenv("GROQ_API_KEY"):
        raise SystemExit("Set GROQ_API_KEY in .env first (console.groq.com).")

    for title, fn in [
        ("1. GROQ SDK", via_groq_sdk),
        ("2. SAME CALL VIA THE OPENAI SDK", via_openai_sdk),
        ("3. TOKENS/SECOND", speed_comparison),
        ("4. TOOL CALLING", tool_calling),
        ("5. TIERED ROUTING", tiered_routing_demo),
    ]:
        print("=" * 70 + f"\n{title}")
        try:
            fn()
        except Exception as exc:
            print(f"  failed: {type(exc).__name__}: {str(exc)[:160]}")
            print("  (a 404 usually means the model id was retired - pin and monitor)")


if __name__ == "__main__":
    main()
