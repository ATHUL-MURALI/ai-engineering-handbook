"""OpenAI API: configured client, usage, structured output, streaming, errors.

Run:  python 01-openai-api.py
Needs: OPENAI_API_KEY
"""

import os

import openai
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

load_dotenv()

MODEL = "gpt-4.1-mini"  # in production: pin the dated id, e.g. -2025-04-14


def make_client() -> OpenAI:
    """Never construct a bare client in production code."""
    return OpenAI(
        timeout=30.0,  # fail fast rather than hang a request
        max_retries=3,  # SDK retries 429/5xx with exponential backoff
    )


def basic(client: OpenAI) -> None:
    res = client.responses.create(
        model=MODEL,
        instructions="You are terse. No preamble.",
        input="Explain a B-tree index in two lines.",
        temperature=0.3,
        max_output_tokens=200,  # always set a ceiling
    )
    print(res.output_text)
    u = res.usage
    print(f"  usage: in={u.input_tokens} out={u.output_tokens} total={u.total_tokens}"
          f" cached={u.input_tokens_details.cached_tokens}")
    print(f"  response id: {res.id}  (usable as previous_response_id)")


def inspect_output_items(client: OpenAI) -> None:
    """`output` is a list of typed items, not a single message."""
    res = client.responses.create(model=MODEL, input="Say 'hi' and nothing else.")
    for item in res.output:
        print(f"  item type={item.type}")


class Summary(BaseModel):
    headline: str
    bullets: list[str]
    sentiment: str


def structured(client: OpenAI) -> None:
    res = client.responses.parse(
        model=MODEL,
        instructions="Summarise the release note.",
        input="v3.2 ships hybrid search, drops Python 3.10, and fixes 14 bugs.",
        text_format=Summary,
        temperature=0,
    )
    summary = res.output_parsed
    print(f"  {summary.headline!r} | {len(summary.bullets)} bullets | {summary.sentiment}")


def streaming(client: OpenAI) -> None:
    print("  ", end="", flush=True)
    with client.responses.stream(
        model=MODEL, input="Count from 1 to 10 separated by spaces."
    ) as stream:
        for event in stream:
            if event.type == "response.output_text.delta":
                print(event.delta, end="", flush=True)
        final = stream.get_final_response()
    print(f"\n  final usage: out={final.usage.output_tokens}")


def conversation_state(client: OpenAI) -> None:
    """previous_response_id keeps history server-side - no resend, no token cost
    for re-uploading, but the tokens are still charged as input."""
    first = client.responses.create(
        model=MODEL, input="My favourite database is Postgres. Remember that."
    )
    second = client.responses.create(
        model=MODEL, input="Which database did I mention?", previous_response_id=first.id
    )
    print("  ", second.output_text.strip())


def error_handling(client: OpenAI) -> None:
    try:
        client.responses.create(model="gpt-does-not-exist", input="hi")
    except openai.NotFoundError as exc:
        print(f"  NotFoundError ({exc.status_code}): bad model id")
    except openai.AuthenticationError:
        print("  AuthenticationError: check OPENAI_API_KEY")

    try:
        # max_output_tokens must be >= 16
        client.responses.create(model=MODEL, input="hi", max_output_tokens=1)
    except openai.BadRequestError as exc:
        print(f"  BadRequestError: {str(exc)[:90]}")

    # The names worth catching explicitly in real code:
    print("  handle by name: RateLimitError, APITimeoutError, APIConnectionError,")
    print("                  BadRequestError, AuthenticationError, APIStatusError")


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    client = make_client()
    for name, fn in [
        ("1. BASIC CALL + USAGE", basic),
        ("2. OUTPUT ITEM TYPES", inspect_output_items),
        ("3. STRUCTURED OUTPUT", structured),
        ("4. STREAMING", streaming),
        ("5. SERVER-SIDE CONVERSATION STATE", conversation_state),
        ("6. ERROR HANDLING", error_handling),
    ]:
        print("=" * 70 + f"\n{name}")
        fn(client)


if __name__ == "__main__":
    main()
