# Streaming

## What it is

Getting tokens as they're generated instead of waiting for the whole response. The
transport is **Server-Sent Events** (SSE): a long-lived HTTP response of
`data: {...}` lines.

## Why it matters more than it looks

Total time doesn't change. **Perceived** time collapses. A 12-second answer that
starts appearing in 400 ms feels fast; the same answer arriving in one lump at
12 seconds feels broken. For any user-facing text, streaming is the default, not
an optimisation.

Second reason: you can **cancel**. A user who sees the answer going wrong can stop
it, and you stop paying for output tokens.

## The three provider shapes

```python
# OpenAI - semantic events
with client.responses.stream(model=..., input=...) as stream:
    for event in stream:
        if event.type == "response.output_text.delta":
            print(event.delta, end="")
    final = stream.get_final_response()

# Anthropic - text_stream helper, or raw events
with client.messages.stream(model=..., max_tokens=..., messages=...) as stream:
    for text in stream.text_stream:
        print(text, end="")
    final = stream.get_final_message()

# Gemini
for chunk in client.models.generate_content_stream(model=..., contents=...):
    print(chunk.text or "", end="")
```

## Streaming structured output

You can stream JSON, but a partial JSON string is not parseable. Options:

1. **Wait for completion** if the payload is small — simplest and usually right.
2. **Stream a text field and send structure separately** (two calls or a tool call).
3. **Incremental parsers** — OpenAI's SDK exposes accumulated parsed snapshots
   during `.stream()` with `text_format`; there are also partial-JSON parsers. Good
   for progressively rendering a form.
4. **Line-delimited JSON** — ask for one JSON object per line, parse each complete
   line. Pragmatic and robust.

## Streaming tool calls

Tool arguments stream as deltas too
(`response.function_call_arguments.delta`). You accumulate per call id until the
call completes, then execute. Don't try to execute partial arguments.

## Usage accounting while streaming

- OpenAI Responses: the final event carries usage; `stream.get_final_response()`.
- OpenAI Chat Completions: you must pass
  `stream_options={"include_usage": True}` or you get no usage at all.
- Anthropic: `message_start` has input tokens, `message_delta` carries output usage.

## Serving it from FastAPI

Return a `StreamingResponse` with `media_type="text/event-stream"` and yield
`data: ...\n\n` frames. Three things people forget:

- `X-Accel-Buffering: no` and `Cache-Control: no-cache`, or a proxy will buffer your
  stream and destroy the effect.
- Handle client disconnect (`await request.is_disconnected()`) and abort the upstream
  call — otherwise you pay for tokens nobody reads.
- Send a heartbeat comment (`: ping\n\n`) every ~15 s to keep idle connections alive.

## On the React side

Use `fetch` + `ReadableStream` (or `EventSource` for plain SSE). Batch state updates
with a small buffer — one `setState` per token will make React the bottleneck at
high token rates.

## Gotchas

- Streamed output can still end in an error mid-stream. Your UI needs an error state
  *after* partial text.
- Content filters may retroactively block; handle a late failure event.
- Don't log every delta — log the assembled result once.
- Streaming + retries is awkward: once bytes are sent you can't transparently retry.
  Decide whether to restart the stream or fail.

## Try it yourself

Run the example: raw event inspection, time-to-first-token measurement, streaming
tool-call argument accumulation, cancellation, and a FastAPI SSE endpoint with a
matching React component.
