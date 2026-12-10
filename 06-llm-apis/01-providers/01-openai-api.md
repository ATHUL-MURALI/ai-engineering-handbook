# OpenAI API

## What it is

The reference implementation everyone else copies. Two text surfaces:

- **Responses API** (`client.responses.*`) — current, recommended. One endpoint for
  text, tools, structured output, vision, reasoning, server-side conversation state
  and hosted tools (web search, file search, code interpreter).
- **Chat Completions** (`client.chat.completions.*`) — the older, still-supported,
  industry-standard shape. Use it when you need the wire format that other
  providers emulate.

## Minimal call

```python
from openai import OpenAI
client = OpenAI()                     # reads OPENAI_API_KEY

res = client.responses.create(
    model="gpt-4.1-mini",
    instructions="You are terse.",    # the system prompt
    input="Explain a B-tree in 2 lines.",
)
print(res.output_text)
print(res.usage.input_tokens, res.usage.output_tokens)
```

## The parameters you'll actually use

| Parameter | Meaning |
|---|---|
| `model` | pin a dated id in prod (`gpt-4.1-mini-2025-04-14`) |
| `instructions` | system prompt |
| `input` | string, or a list of message dicts, or multimodal parts |
| `temperature`, `top_p` | sampling; change one, not both |
| `max_output_tokens` | output ceiling — always set it |
| `text.format` | `json_object` or `json_schema` (structured outputs) |
| `tools` / `tool_choice` | function calling + hosted tools |
| `stream=True` | server-sent events |
| `previous_response_id` | server-side conversation state, no resend |
| `store` | whether the response is retained for later retrieval |
| `prompt_cache_key` | improves cache-hit routing |
| `reasoning={"effort": ...}` | reasoning models only |

## Things that are genuinely new vs chat/completions

- `output_text` convenience property instead of digging into `choices[0]`.
- `output` is a **list of typed items** (`message`, `function_call`,
  `reasoning`, `web_search_call`…) — richer than one message object.
- `client.responses.parse(..., text_format=PydanticModel)` gives you a typed object.
- `previous_response_id` removes the need to resend history.
- Hosted tools run on OpenAI's side; you don't implement them.

## Client configuration you should always set

```python
client = OpenAI(
    timeout=30.0,          # seconds; SDK default is generous
    max_retries=3,         # SDK retries 429/5xx with backoff
)
```

## Errors worth handling by name

`RateLimitError` (429), `APITimeoutError`, `APIConnectionError`,
`BadRequestError` (400 — your schema/params are wrong),
`AuthenticationError` (401), `APIStatusError` (catch-all with `.status_code`).

## Gotchas

- `temperature` is not supported (or is fixed) on some reasoning models.
- `max_output_tokens` too low truncates JSON → parse failures. Leave headroom.
- `store=True` retains data server-side; check your compliance posture.
- Organisation-level rate limits are shared across your whole org, not per key.

## Try it yourself

Run the example: a configured client, a basic call, usage reporting, structured
output, streaming, and named error handling in one file.
