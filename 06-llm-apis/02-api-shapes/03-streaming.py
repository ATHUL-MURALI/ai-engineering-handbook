"""Streaming: events, time-to-first-token, tool-call deltas, cancellation.

Run:  python 03-streaming.py
Needs: OPENAI_API_KEY  (ANTHROPIC_API_KEY optional)

See also: 03-streaming-server.py (FastAPI SSE) and 03-streaming-ui.jsx (React).
"""

import json
import os
import time
from collections import defaultdict

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = "gpt-4.1-mini"


def inspect_events(client: OpenAI) -> None:
    counts: defaultdict[str, int] = defaultdict(int)
    with client.responses.stream(
        model=MODEL, input="Write one sentence about indexes.", max_output_tokens=80
    ) as stream:
        for event in stream:
            counts[event.type] += 1
    for name, n in sorted(counts.items()):
        print(f"  {n:>4}  {name}")


def time_to_first_token(client: OpenAI) -> None:
    prompt = "Write 120 words about database indexing."

    # non-streaming: you wait for everything
    t0 = time.perf_counter()
    res = client.responses.create(model=MODEL, input=prompt, max_output_tokens=300)
    total_blocking = time.perf_counter() - t0

    # streaming: measure first delta
    t0 = time.perf_counter()
    ttft = None
    chars = 0
    with client.responses.stream(model=MODEL, input=prompt, max_output_tokens=300) as s:
        for event in s:
            if event.type == "response.output_text.delta":
                if ttft is None:
                    ttft = time.perf_counter() - t0
                chars += len(event.delta)
    total_stream = time.perf_counter() - t0

    print(f"  blocking : first text at {total_blocking:.2f}s, done at {total_blocking:.2f}s")
    print(f"  streaming: first text at {ttft:.2f}s, done at {total_stream:.2f}s")
    print(f"  perceived latency improvement: {total_blocking - (ttft or 0):.2f}s")


def stream_tool_calls(client: OpenAI) -> None:
    """Tool arguments arrive as deltas. Accumulate, THEN execute."""
    tools = [{
        "type": "function",
        "name": "create_ticket",
        "description": "Create a support ticket.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "severity": {"type": "string", "enum": ["sev1", "sev2", "sev3"]},
                "component": {"type": "string"},
            },
            "required": ["title", "severity", "component"],
            "additionalProperties": False,
        },
        "strict": True,
    }]

    buffers: defaultdict[str, str] = defaultdict(str)
    with client.responses.stream(
        model=MODEL,
        input="Open a ticket: the nightly ETL has failed for 3 days. It's blocking us.",
        tools=tools,
    ) as stream:
        for event in stream:
            if event.type == "response.function_call_arguments.delta":
                buffers[event.item_id] += event.delta
                print(f"    delta: {event.delta!r}")
            elif event.type == "response.output_item.done" and event.item.type == "function_call":
                args = json.loads(buffers[event.item.id] or event.item.arguments)
                print(f"  complete call: {event.item.name}({args})")


def cancellation(client: OpenAI) -> None:
    """Breaking out of the stream stops generation -> you stop paying."""
    printed = 0
    with client.responses.stream(
        model=MODEL, input="Write 500 words about B-trees.", max_output_tokens=800
    ) as stream:
        for event in stream:
            if event.type == "response.output_text.delta":
                printed += len(event.delta)
                if printed > 120:
                    stream.close()  # abort the HTTP request
                    break
    print(f"  stopped after ~{printed} characters instead of 500 words")


def anthropic_streaming() -> None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("  (skipped - no ANTHROPIC_API_KEY)")
        return
    from anthropic import Anthropic

    client = Anthropic()
    print("  ", end="", flush=True)
    with client.messages.stream(
        model="claude-haiku-4-5",
        max_tokens=120,
        messages=[{"role": "user", "content": "One sentence about indexes."}],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
        final = stream.get_final_message()
    print(f"\n  usage out={final.usage.output_tokens}")


def chat_completions_usage(client: OpenAI) -> None:
    """With chat.completions you MUST opt in to usage while streaming."""
    stream = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "Say hi."}],
        stream=True,
        stream_options={"include_usage": True},  # <- easy to forget
        max_tokens=20,
    )
    usage = None
    for chunk in stream:
        if chunk.usage:
            usage = chunk.usage
    print(f"  usage from the final chunk: {usage}")


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = OpenAI(timeout=60.0)
    for title, fn in [
        ("1. WHAT EVENTS LOOK LIKE", lambda: inspect_events(client)),
        ("2. TIME TO FIRST TOKEN", lambda: time_to_first_token(client)),
        ("3. STREAMING TOOL-CALL ARGUMENTS", lambda: stream_tool_calls(client)),
        ("4. CANCELLATION", lambda: cancellation(client)),
        ("5. ANTHROPIC", anthropic_streaming),
        ("6. USAGE WHILE STREAMING (chat.completions)",
         lambda: chat_completions_usage(client)),
    ]:
        print("=" * 70 + f"\n{title}")
        fn()


if __name__ == "__main__":
    main()
