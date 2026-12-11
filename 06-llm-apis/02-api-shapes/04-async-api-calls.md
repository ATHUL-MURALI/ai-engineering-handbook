# Async API Calls

## What it is

Using `async`/`await` so your process can have many LLM requests in flight at once.
LLM calls are **I/O-bound and slow** (hundreds of ms to tens of seconds), so this is
the single biggest throughput lever in an LLM application.

```python
from openai import AsyncOpenAI
client = AsyncOpenAI()

res = await client.responses.create(model=..., input=...)
```

Every major SDK ships an async client: `AsyncOpenAI`, `AsyncAnthropic`,
`client.aio.models.generate_content` (Gemini), `AsyncGroq`.

## The core pattern

```python
results = await asyncio.gather(*(classify(client, t) for t in tickets))
```

10 tickets sequentially at 1 s each = 10 s. Concurrently ≈ 1 s. That's it — that's
the whole win.

## Bound the concurrency

Unbounded `gather` over 5,000 items will hit rate limits and exhaust connections.
Use a semaphore:

```python
sem = asyncio.Semaphore(20)

async def limited(item):
    async with sem:
        return await call(item)
```

Pick the limit from your rate limit (RPM/TPM), not from ambition. 10–30 is a
reasonable starting range for most accounts.

## Handle partial failure

`asyncio.gather(..., return_exceptions=True)` returns exceptions instead of blowing
up the whole batch. Then you can retry only the failures. Without it, one 429 loses
4,999 successful results.

`asyncio.as_completed` lets you process results as they arrive — better for
streaming progress to a UI.

## In FastAPI

FastAPI is async-native. Rules:

1. Use `async def` endpoints and the **async** LLM client.
2. Create the client **once** in `lifespan`, store it on `app.state`. A new client
   per request means a new connection pool per request.
3. Never call a blocking SDK inside `async def` — it stalls the whole event loop.
   If you must, use `await asyncio.to_thread(blocking_fn, ...)`.
4. For fire-and-forget work, use a real task queue, not `BackgroundTasks`, if the
   work must survive a restart.

## Timeouts and cancellation

```python
async with asyncio.timeout(20):          # 3.11+
    res = await client.responses.create(...)
```

Cancellation propagates: if the HTTP client disconnects, FastAPI cancels the task
and the SDK aborts the upstream request. That's free money saved — but only if you
didn't swallow `CancelledError`.

## When async doesn't help

- One user waiting for one answer — use streaming instead.
- CPU-bound work (tokenising 1 GB of text) — use processes.
- If your code is fully sync and small, `ThreadPoolExecutor` gets you most of the
  concurrency win with less rewriting.

## Gotchas

- Mixing sync and async clients in one process is fine, but never call the sync one
  from an async function.
- `asyncio.run()` inside a running loop raises. In Jupyter, just `await`.
- Retries multiply concurrency: 20 concurrent × 3 retries can look like 60 requests
  to the provider. Count retries against your limit.
- Remember to `await client.close()` (or use the context manager) on shutdown.

## Try it yourself

Run the example: sequential vs concurrent timing, a bounded semaphore, partial
failure handling, `as_completed` progress, per-call timeouts, and a FastAPI app that
does it correctly.
