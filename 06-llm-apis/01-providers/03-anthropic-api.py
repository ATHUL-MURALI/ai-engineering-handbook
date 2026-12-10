"""Anthropic API: blocks, token counting, caching, adaptive thinking + effort,
native structured output, streaming.

Run:  python 03-anthropic-api.py
Needs: ANTHROPIC_API_KEY. anthropic>=1.0 (current Claude models take no temperature /
       top_p / top_k - effort and thinking are the controls).
"""

import os

from anthropic import Anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

MODEL = "claude-opus-5"        # the default choice
FAST = "claude-haiku-4-5"      # cheap and quick; IDs have no date suffix


def basic(client: Anthropic) -> None:
    msg = client.messages.create(
        model=MODEL,
        max_tokens=1000,  # REQUIRED - there is no "generate until done"
        system="You are terse. No preamble.",  # a PARAMETER, not a message
        messages=[{"role": "user", "content": "Explain a B-tree index in two lines."}],
        output_config={"effort": "low"},  # low | medium | high | xhigh | max
    )
    if msg.stop_reason == "refusal":  # check BEFORE reading content
        print("  (refused)")
        return
    text = next(b.text for b in msg.content if b.type == "text")
    print(" ", text.strip())
    print(f"  stop_reason={msg.stop_reason}  "
          f"usage: in={msg.usage.input_tokens} out={msg.usage.output_tokens}")
    if msg.stop_reason == "max_tokens":
        print("  !! truncated - do not try to parse this as JSON")


def blocks(client: Anthropic) -> None:
    """content is always a LIST OF TYPED BLOCKS."""
    msg = client.messages.create(
        model=FAST, max_tokens=100,
        messages=[{"role": "user", "content": "Say hi."}],
    )
    for block in msg.content:
        print(f"  block type={block.type}")


def count_before_sending(client: Anthropic) -> None:
    result = client.messages.count_tokens(
        model=MODEL,
        system="You are terse.",
        messages=[{"role": "user", "content": "Summarise the Treaty of Westphalia."}],
    )
    print(f"  this request will cost {result.input_tokens} input tokens")


def caching(client: Anthropic) -> None:
    big_policy = "\n".join(
        f"Rule {i}: escalate tier-{i % 3 + 1} issues after {i % 5 + 1} days."
        for i in range(1, 400)
    )
    for i in (1, 2):
        msg = client.messages.create(
            model=MODEL,
            max_tokens=300,
            system=[
                {
                    "type": "text",
                    "text": "You are a support assistant.\n" + big_policy,
                    "cache_control": {"type": "ephemeral"},  # cache up to here
                }
            ],
            messages=[{"role": "user", "content": "Summarise rule 7."}],
            output_config={"effort": "low"},
        )
        u = msg.usage
        print(f"  call {i}: write={u.cache_creation_input_tokens} "
              f"read={u.cache_read_input_tokens} plain_in={u.input_tokens}")


def adaptive_thinking(client: Anthropic) -> None:
    """The model decides how much to think; effort sets how hard it tries."""
    msg = client.messages.create(
        model=MODEL,
        max_tokens=16000,
        thinking={"type": "adaptive", "display": "summarized"},  # default: omitted
        output_config={"effort": "high"},
        messages=[{
            "role": "user",
            "content": "A train leaves at 14:10 doing 90km/h; another leaves the same "
                       "station at 14:40 doing 120km/h. When does the second catch up?",
        }],
    )
    for block in msg.content:
        if block.type == "thinking":
            print(f"  [thinking summary, {len(block.thinking)} chars] "
                  f"{block.thinking[:110].replace(chr(10), ' ')}...")
        elif block.type == "text":
            print("  [answer]", block.text.strip()[:200])


class Release(BaseModel):
    version: str
    features: list[str]
    breaking_changes: list[str]


def structured_output(client: Anthropic) -> None:
    """Native structured output: the response is validated against the model."""
    msg = client.messages.parse(
        model=FAST,
        max_tokens=1000,
        messages=[{
            "role": "user",
            "content": "v3.2 ships hybrid search and reranking, drops Python 3.10.",
        }],
        output_format=Release,
    )
    release: Release = msg.parsed_output
    print(" ", release.model_dump())


def streaming(client: Anthropic) -> None:
    print("  ", end="", flush=True)
    with client.messages.stream(
        model=FAST, max_tokens=200,
        messages=[{"role": "user", "content": "Count 1 to 10, space separated."}],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
        final = stream.get_final_message()
    print(f"\n  out tokens: {final.usage.output_tokens}")


def main() -> None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY in .env first.")

    client = Anthropic(timeout=60.0, max_retries=3)
    for title, fn in [
        ("1. BASIC (EFFORT, NOT TEMPERATURE)", basic),
        ("2. CONTENT BLOCKS", blocks),
        ("3. COUNT TOKENS BEFORE SENDING", count_before_sending),
        ("4. PROMPT CACHING", caching),
        ("5. ADAPTIVE THINKING", adaptive_thinking),
        ("6. NATIVE STRUCTURED OUTPUT", structured_output),
        ("7. STREAMING", streaming),
    ]:
        print("=" * 70 + f"\n{title}")
        fn(client)


if __name__ == "__main__":
    main()
