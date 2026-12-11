"""FastAPI SSE endpoint that streams an LLM response, with the three things
people forget: no-buffering headers, disconnect handling, heartbeats.

Run:  uvicorn 03-streaming-server:app --reload --port 8000
Then: curl -N "http://localhost:8000/chat?q=explain+b-trees"
Or open the React component in 03-streaming-ui.jsx.
"""

import asyncio
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI

load_dotenv()

MODEL = "gpt-4.1-mini"
HEARTBEAT_SECONDS = 15


@asynccontextmanager
async def lifespan(app: FastAPI):
    # One shared client for the process; opening one per request is a common bug.
    app.state.llm = AsyncOpenAI(timeout=60.0, max_retries=2)
    yield
    await app.state.llm.close()


app = FastAPI(title="SSE streaming demo", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    # Without this, nginx buffers the whole response and streaming does nothing.
    "X-Accel-Buffering": "no",
}


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def generate(request: Request, question: str) -> AsyncIterator[str]:
    client: AsyncOpenAI = request.app.state.llm
    last_beat = asyncio.get_running_loop().time()

    try:
        async with client.responses.stream(
            model=MODEL,
            instructions="You are a concise engineering assistant.",
            input=question,
            max_output_tokens=600,
        ) as stream:
            async for event in stream:
                # Stop paying for tokens nobody will read.
                if await request.is_disconnected():
                    await stream.close()
                    return

                now = asyncio.get_running_loop().time()
                if now - last_beat > HEARTBEAT_SECONDS:
                    last_beat = now
                    yield ": ping\n\n"  # comment frame: keeps proxies awake

                if event.type == "response.output_text.delta":
                    yield sse("delta", {"text": event.delta})
                elif event.type == "response.error":
                    yield sse("error", {"message": str(event.error)})

            final = await stream.get_final_response()
            yield sse("done", {
                "input_tokens": final.usage.input_tokens,
                "output_tokens": final.usage.output_tokens,
            })
    except Exception as exc:
        # A stream can fail AFTER partial text has been sent - the client needs
        # an error state that coexists with partial output.
        yield sse("error", {"message": f"{type(exc).__name__}: {exc}"})


@app.get("/chat")
async def chat(request: Request, q: str) -> StreamingResponse:
    return StreamingResponse(
        generate(request, q), media_type="text/event-stream", headers=SSE_HEADERS
    )


@app.get("/health")
async def health() -> dict[str, object]:
    return {"ok": True, "model": MODEL, "key_configured": bool(os.getenv("OPENAI_API_KEY"))}
