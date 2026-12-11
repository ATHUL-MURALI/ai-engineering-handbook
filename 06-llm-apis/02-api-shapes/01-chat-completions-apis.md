# Chat / Completions APIs

## What it is

The **de facto standard wire format** for LLMs, introduced by OpenAI and now copied
by almost everyone: Groq, Together, Fireworks, Ollama, vLLM, DeepSeek, xAI, Mistral,
HF's router, and OpenAI-compatible layers in front of Anthropic and Gemini.

```python
res = client.chat.completions.create(
    model="gpt-4.1-mini",
    messages=[
        {"role": "system",    "content": "You are terse."},
        {"role": "user",      "content": "hi"},
        {"role": "assistant", "content": "hello"},
        {"role": "user",      "content": "what did I just say?"},
    ],
)
res.choices[0].message.content
```

## The three roles (plus two)

- `system` — developer instructions. First message.
- `user` — the human.
- `assistant` — previous model replies (you supply these; the model has no memory).
- `tool` — the result of a tool call, referencing `tool_call_id`.
- `developer` — newer alias for `system` on some models.

## The response envelope

```
choices[0].message.content        the text
choices[0].message.tool_calls     list of requested tool calls
choices[0].finish_reason          stop | length | tool_calls | content_filter
usage.prompt_tokens               input
usage.completion_tokens           output
usage.total_tokens
```

**Always check `finish_reason`.** `length` means truncated; parsing that as JSON is
a bug waiting to happen.

## Why it's still worth knowing (even though Responses is newer)

1. **Portability.** One code path talks to a dozen providers. Your provider
   abstraction should speak this shape.
2. **Local models.** vLLM, Ollama, LM Studio and llama.cpp all serve it.
3. **Ecosystem.** Most tutorials, proxies (LiteLLM), gateways and observability
   tools assume it.

## Legacy: the *completions* API

`client.completions.create(prompt="...")` — no roles, pure text continuation. It is
deprecated for chat models and you shouldn't start anything new with it. Mentioned
because "completions" in old code/docs means this, not chat completions.

## The parameters

| Parameter | Notes |
|---|---|
| `messages` | the whole conversation, every time |
| `max_tokens` / `max_completion_tokens` | output cap (newer models use the latter) |
| `temperature`, `top_p` | sampling |
| `stop` | up to 4 stop sequences |
| `n` | multiple completions (costs n× output) |
| `response_format` | `json_object` or `json_schema` |
| `tools`, `tool_choice`, `parallel_tool_calls` | function calling |
| `seed` | best-effort reproducibility |
| `logprobs`, `top_logprobs` | token probabilities — useful for confidence |
| `frequency_penalty`, `presence_penalty` | repetition control (rarely needed) |
| `stream`, `stream_options={"include_usage": True}` | SSE |
| `user` | end-user id for abuse tracking |

## Chat Completions vs Responses (OpenAI)

| | Chat Completions | Responses |
|---|---|---|
| Portability | universal | OpenAI-only |
| History | you resend it | `previous_response_id` |
| Output | one message | list of typed items |
| Hosted tools | no | yes (web search, file search, code interpreter) |
| Reasoning items | not surfaced | surfaced and reusable |
| Recommended for new OpenAI work | no | yes |

Sensible strategy: **Responses for OpenAI-specific features, Chat Completions as
your portable fallback path.**

## Gotchas

- Messages must be resent in full each call — that's why history management matters.
- `max_tokens` was renamed `max_completion_tokens` for newer OpenAI models; older
  clones still use `max_tokens`.
- `seed` gives *best-effort* determinism, not a guarantee.
- Streaming responses don't include `usage` unless you ask via `stream_options`.
- Two consecutive `user` messages are legal here (unlike Anthropic) but confuse some
  clones.

## Try it yourself

Run the example: multi-turn history, `finish_reason` handling, `logprobs` as a
confidence signal, `n>1` sampling, and the identical code pointed at three different
providers.
