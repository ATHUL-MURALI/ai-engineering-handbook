"""Async API calls: sequential vs concurrent, bounded concurrency, partial
failures, as_completed progress, per-call timeouts.

Run:  python 04-async-api-calls.py
Needs: OPENAI_API_KEY

See also: 04-async-fastapi.py for the web-service version.
"""

import asyncio
import os
import time

from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel

load_dotenv()

MODEL = "gpt-4.1-mini"

TICKETS = [
    "I was charged twice this month",
    "The CSV export never finishes",
    "Can you add Okta SSO?",
    "Where do I download my invoice?",
    "Dark mode is unreadable on iOS",
    "Please cancel my subscription",
    "Bulk import silently drops rows",
    "How do I invite a teammate?",
]


class Label(BaseModel):
    label: str


async def classify(client: AsyncOpenAI, text: str) -> str:
    res = await client.responses.parse(
        model=MODEL,
        instructions="Classify: billing, bug, feature_request, howto. One label.",
        input=text,
        text_format=Label,
        temperature=0,
    )
    return res.output_parsed.label


async def sequential(client: AsyncOpenAI) -> float:
    t0 = time.perf_counter()
    for text in TICKETS:
        await classify(client, text)  # one at a time - the mistake
    return time.perf_counter() - t0


async def concurrent(client: AsyncOpenAI) -> float:
    t0 = time.perf_counter()
    await asyncio.gather(*(classify(client, t) for t in TICKETS))
    return time.perf_counter() - t0


async def bounded(client: AsyncOpenAI, limit: int = 3) -> float:
    """Size the semaphore from your rate limit, not from ambition."""
    sem = asyncio.Semaphore(limit)

    async def limited(text: str) -> str:
        async with sem:
            return await classify(client, text)

    t0 = time.perf_counter()
    await asyncio.gather(*(limited(t) for t in TICKETS))
    return time.perf_counter() - t0


async def partial_failure(client: AsyncOpenAI) -> None:
    """One bad item must not lose the whole batch."""

    async def maybe_fail(i: int, text: str) -> str:
        if i == 2:
            # simulate a provider error on one item
            raise RuntimeError("simulated 429 on item 2")
        return await classify(client, text)

    results = await asyncio.gather(
        *(maybe_fail(i, t) for i, t in enumerate(TICKETS[:5])),
        return_exceptions=True,  # <- without this you lose everything
    )
    ok = [r for r in results if not isinstance(r, Exception)]
    failed = [(i, r) for i, r in enumerate(results) if isinstance(r, Exception)]
    print(f"  succeeded: {len(ok)}  failed: {len(failed)}")
    for i, exc in failed:
        print(f"    item {i}: {exc}  -> retry just this one")


async def progress_as_completed(client: AsyncOpenAI) -> None:
    """Process results as they arrive instead of waiting for the slowest."""

    async def tagged(text: str) -> tuple[str, str]:
        return text, await classify(client, text)

    tasks = [asyncio.create_task(tagged(t)) for t in TICKETS[:5]]
    done = 0
    for coro in asyncio.as_completed(tasks):
        text, label = await coro
        done += 1
        print(f"  [{done}/{len(tasks)}] {label:<16} {text[:40]}")


async def with_timeout(client: AsyncOpenAI) -> None:
    try:
        async with asyncio.timeout(0.01):  # deliberately impossible
            await classify(client, "I was charged twice")
    except TimeoutError:
        print("  TimeoutError raised and the upstream request was cancelled")

    async with asyncio.timeout(30):
        label = await classify(client, "I was charged twice")
    print(f"  with a sane timeout: {label}")


async def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    async with AsyncOpenAI(timeout=30.0, max_retries=3) as client:
        print("=" * 70 + f"\n1. TIMING ({len(TICKETS)} classifications)")
        seq = await sequential(client)
        con = await concurrent(client)
        bnd = await bounded(client, limit=3)
        print(f"  sequential          {seq:5.2f}s")
        print(f"  gather (unbounded)  {con:5.2f}s   ({seq / con:.1f}x faster)")
        print(f"  gather (limit=3)    {bnd:5.2f}s   safer against rate limits")

        print("=" * 70 + "\n2. PARTIAL FAILURE")
        await partial_failure(client)

        print("=" * 70 + "\n3. as_completed PROGRESS")
        await progress_as_completed(client)

        print("=" * 70 + "\n4. PER-CALL TIMEOUTS")
        await with_timeout(client)


if __name__ == "__main__":
    asyncio.run(main())
