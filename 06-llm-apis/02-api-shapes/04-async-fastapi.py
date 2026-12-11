"""Async LLM calls done correctly in FastAPI.

The four rules:
  1. async def endpoints + the ASYNC client
  2. one client for the process, created in lifespan
  3. never call blocking code in an async endpoint (use asyncio.to_thread)
  4. bound concurrency with a semaphore sized to your rate limit

Run:  uvicorn 04-async-fastapi:app --reload --port 8000
Try:  curl -X POST localhost:8000/classify -H "content-type: application/json" \
        -d '{"tickets":["charged twice","export hangs","add SSO"]}'
"""

import asyncio
import os
import time
from contextlib import asynccontextmanager
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

load_dotenv()

MODEL = "gpt-4.1-mini"
MAX_CONCURRENT = 10  # size this from your provider's RPM, not from optimism


class ClassifyRequest(BaseModel):
    tickets: list[str] = Field(min_length=1, max_length=100)


class Classification(BaseModel):
    label: Literal["billing", "bug", "feature_request", "howto", "unknown"]
    confidence: float = Field(ge=0, le=1)


class TicketResult(BaseModel):
    ticket: str
    label: str | None
    confidence: float | None
    error: str | None = None


class ClassifyResponse(BaseModel):
    results: list[TicketResult]
    elapsed_ms: int
    succeeded: int
    failed: int


@asynccontextmanager
async def lifespan(app: FastAPI):
    # RULE 2: one client per process, not per request.
    app.state.llm = AsyncOpenAI(timeout=30.0, max_retries=3)
    app.state.sem = asyncio.Semaphore(MAX_CONCURRENT)
    yield
    await app.state.llm.close()


app = FastAPI(title="async LLM service", lifespan=lifespan)


async def classify_one(
    client: AsyncOpenAI, sem: asyncio.Semaphore, ticket: str
) -> Classification:
    async with sem:  # RULE 4
        async with asyncio.timeout(25):
            res = await client.responses.parse(
                model=MODEL,
                instructions=(
                    "Classify a support ticket. Use 'unknown' when unclear. "
                    "confidence is your own probability estimate."
                ),
                input=f"<ticket>{ticket}</ticket>",
                text_format=Classification,
                temperature=0,
            )
    return res.output_parsed


@app.post("/classify", response_model=ClassifyResponse)
async def classify(req: ClassifyRequest) -> ClassifyResponse:
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(503, "OPENAI_API_KEY not configured")

    client: AsyncOpenAI = app.state.llm
    sem: asyncio.Semaphore = app.state.sem

    t0 = time.perf_counter()
    outcomes = await asyncio.gather(
        *(classify_one(client, sem, t) for t in req.tickets),
        return_exceptions=True,  # RULE: one failure must not lose the batch
    )
    elapsed = time.perf_counter() - t0

    results: list[TicketResult] = []
    for ticket, outcome in zip(req.tickets, outcomes, strict=True):
        if isinstance(outcome, BaseException):
            results.append(TicketResult(
                ticket=ticket, label=None, confidence=None,
                error=f"{type(outcome).__name__}: {outcome}",
            ))
        else:
            results.append(TicketResult(
                ticket=ticket, label=outcome.label, confidence=outcome.confidence
            ))

    failed = sum(1 for r in results if r.error)
    return ClassifyResponse(
        results=results,
        elapsed_ms=round(elapsed * 1000),
        succeeded=len(results) - failed,
        failed=failed,
    )


def expensive_sync_work(text: str) -> int:
    """Pretend this is a blocking library (a tokeniser, a PDF parser, an old SDK)."""
    total = 0
    for _ in range(200_000):
        total += len(text)
    return total


@app.post("/mixed")
async def mixed(req: ClassifyRequest) -> dict[str, object]:
    """RULE 3: blocking work goes to a thread so the event loop keeps serving."""
    client: AsyncOpenAI = app.state.llm
    sem: asyncio.Semaphore = app.state.sem

    llm_task = classify_one(client, sem, req.tickets[0])
    cpu_task = asyncio.to_thread(expensive_sync_work, req.tickets[0])
    classification, cpu_result = await asyncio.gather(llm_task, cpu_task)
    return {"label": classification.label, "cpu_result": cpu_result}


@app.get("/health")
async def health() -> dict[str, object]:
    return {"ok": True, "max_concurrent": MAX_CONCURRENT}
