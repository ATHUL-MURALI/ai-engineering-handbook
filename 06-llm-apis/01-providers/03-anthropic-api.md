# Anthropic API

## What it is

Claude's API. One main endpoint — **Messages** — with a design that is unusually
explicit: content is always a list of typed blocks, `max_tokens` is mandatory, and
tool use is first-class rather than bolted on.

## Minimal call

```python
from anthropic import Anthropic
client = Anthropic()                      # reads ANTHROPIC_API_KEY

msg = client.messages.create(
    model="claude-opus-5",
    max_tokens=1024,                      # REQUIRED
    system="You are terse.",              # top-level, not a message
    messages=[{"role": "user", "content": "Explain a B-tree in 2 lines."}],
    output_config={"effort": "low"},      # the quality/cost dial
)
print(next(b.text for b in msg.content if b.type == "text"))
print(msg.usage.input_tokens, msg.usage.output_tokens)
```

## The shape you must internalise

`msg.content` is a **list of blocks**, each with a `type`:

- `text` — prose
- `thinking` — the model's reasoning (a summary if you ask for `display: "summarized"`)
- `tool_use` — the model wants you to run a tool (`id`, `name`, `input`)

And when you reply with a result, you send a `user` message containing a
`tool_result` block referencing that `tool_use_id`. That loop is the whole agent
protocol; there's no magic.

`msg.stop_reason` tells you why it stopped: `end_turn`, `max_tokens`, `tool_use`,
`stop_sequence`, `refusal`.

## Distinctive features

| Feature | How |
|---|---|
| Prompt caching | `"cache_control": {"type": "ephemeral"}` on a content block |
| Effort | `output_config={"effort": "low" \| "medium" \| "high" \| "xhigh" \| "max"}` |
| Adaptive thinking | `thinking={"type": "adaptive", "display": "summarized"}` |
| Structured output | `client.messages.parse(..., output_format=MyModel)` → `.parsed_output` |
| Strict tools | `"strict": True` on a tool — arguments always match its schema |
| Token counting | `client.messages.count_tokens(...)` before you send |
| Streaming | `with client.messages.stream(...) as s: for t in s.text_stream:` |
| Batch | `client.messages.batches.create(...)`, ~50% cheaper |
| Files / PDFs | document content blocks, native PDF understanding |
| Long output | high `max_tokens` on current models |

## Conventions that differ from OpenAI

- `system` is a **parameter**, not a message with `role: "system"`.
- `max_tokens` is **required** — there is no "just generate until done".
- Messages must alternate user/assistant and **must start with `user`**.
- **No `temperature` / `top_p` / `top_k`** on current models (the 1.x SDK doesn't even accept
  them). Use `effort` to trade quality for cost, and adaptive thinking for hard problems.
- Model IDs have no date suffix: `claude-opus-5`, `claude-sonnet-5`, `claude-haiku-4-5`.
- Tools take `input_schema`; OpenAI takes `parameters`.
- No `n` parameter (one completion per call).

## Client configuration

```python
client = Anthropic(timeout=30.0, max_retries=3)
```

Errors: `RateLimitError`, `APITimeoutError`, `APIConnectionError`,
`BadRequestError`, `OverloadedError` (529 — retry with backoff),
`AuthenticationError`.

## Gotchas

- Forgetting `max_tokens` is the #1 first-run error.
- Two consecutive `user` messages is a 400. Merge them.
- `thinking={"type": "enabled", "budget_tokens": N}` is the old form — current models
  reject it with a 400. Use `{"type": "adaptive"}` plus `effort`.
- `thinking` blocks must be passed back unchanged when you continue a tool-use conversation.
- Check `stop_reason == "refusal"` before reading `content`; production code can add the
  server-side `fallbacks` option so a refused request is retried on another model.
- Cached prefixes have a per-model minimum length; below it, `cache_control` is a
  no-op.
- `stop_reason == "max_tokens"` means truncation — check it before parsing JSON.

## Try it yourself

Run the example: a basic call with `effort` instead of temperature, block inspection, token
counting, prompt caching, adaptive thinking with a summary, native structured output via
`messages.parse`, and streaming.
