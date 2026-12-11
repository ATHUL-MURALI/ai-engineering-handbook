"""Responses API: typed output items, server-side state, semantic streaming,
hosted tools, reasoning effort -- and the same task in Chat Completions.

Run:  python 02-responses-apis.py
Needs: OPENAI_API_KEY
"""

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = "gpt-4.1-mini"
REASONING_MODEL = "o4-mini"


def output_items(client: OpenAI) -> None:
    """`output` is a list of typed items - this is what agent loops iterate."""
    res = client.responses.create(
        model=MODEL,
        instructions="You are terse.",
        input="Name the two most common Postgres index types.",
        max_output_tokens=100,
    )
    for item in res.output:
        detail = ""
        if item.type == "message":
            detail = " | " + "".join(
                c.text for c in item.content if c.type == "output_text"
            )[:60]
        print(f"  type={item.type}{detail}")
    print(f"  output_text convenience: {res.output_text.strip()[:70]}")


def server_side_state(client: OpenAI) -> None:
    first = client.responses.create(
        model=MODEL, input="I run Postgres 17 on RDS.", store=True
    )
    second = client.responses.create(
        model=MODEL,
        input="Which version did I say?",
        previous_response_id=first.id,  # needs store=True on the previous call
    )
    print("  ", second.output_text.strip())
    print(f"  note: input tokens still charged for history "
          f"({second.usage.input_tokens} in)")


def semantic_streaming(client: OpenAI) -> None:
    """Named events, not raw deltas - much easier to drive a UI."""
    seen: dict[str, int] = {}
    print("  text: ", end="", flush=True)
    with client.responses.stream(
        model=MODEL, input="Count 1 to 8, space separated.", max_output_tokens=60
    ) as stream:
        for event in stream:
            seen[event.type] = seen.get(event.type, 0) + 1
            if event.type == "response.output_text.delta":
                print(event.delta, end="", flush=True)
        final = stream.get_final_response()
    print()
    print(f"  event types seen: {sorted(seen)}")
    print(f"  final usage: out={final.usage.output_tokens}")


def hosted_tool(client: OpenAI) -> None:
    """OpenAI runs this tool. You implement nothing."""
    try:
        res = client.responses.create(
            model="gpt-4.1",
            input="What is the latest stable Postgres major version? Answer in one line.",
            tools=[{"type": "web_search"}],
        )
        for item in res.output:
            print(f"  item: {item.type}")
        print(" ", res.output_text.strip()[:200])
    except Exception as exc:
        print(f"  unavailable on this account/model: {str(exc)[:120]}")


def reasoning_effort(client: OpenAI) -> None:
    puzzle = ("A train leaves at 14:10 doing 90 km/h. Another leaves the same station "
              "at 14:40 doing 120 km/h. At what clock time does the second catch up?")
    for effort in ("low", "high"):
        try:
            res = client.responses.create(
                model=REASONING_MODEL,
                input=puzzle,
                reasoning={"effort": effort},
                max_output_tokens=2000,
            )
            reasoning_tokens = res.usage.output_tokens_details.reasoning_tokens
            print(f"  effort={effort:<5} reasoning_tokens={reasoning_tokens:<5} "
                  f"-> {res.output_text.strip()[:70]}")
        except Exception as exc:
            print(f"  effort={effort}: {str(exc)[:110]}")


def side_by_side(client: OpenAI) -> None:
    task = "Summarise in one sentence: v3.2 adds hybrid search and drops Python 3.10."

    r1 = client.responses.create(
        model=MODEL, instructions="You are terse.", input=task, max_output_tokens=80
    )
    print("  responses      :", r1.output_text.strip())
    print(f"                   usage.input_tokens={r1.usage.input_tokens}")

    r2 = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "You are terse."},
            {"role": "user", "content": task},
        ],
        max_tokens=80,
    )
    print("  chat.completions:", r2.choices[0].message.content.strip())
    print(f"                   usage.prompt_tokens={r2.usage.prompt_tokens}")


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI(timeout=60.0, max_retries=3)
    for title, fn in [
        ("1. TYPED OUTPUT ITEMS", output_items),
        ("2. SERVER-SIDE CONVERSATION STATE", server_side_state),
        ("3. SEMANTIC STREAMING EVENTS", semantic_streaming),
        ("4. HOSTED TOOL (web_search)", hosted_tool),
        ("5. REASONING EFFORT", reasoning_effort),
        ("6. SAME TASK IN BOTH APIS", side_by_side),
    ]:
        print("=" * 70 + f"\n{title}")
        try:
            fn(client)
        except Exception as exc:
            print(f"  section failed: {type(exc).__name__}: {str(exc)[:140]}")


if __name__ == "__main__":
    main()
