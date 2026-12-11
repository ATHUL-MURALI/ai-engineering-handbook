# Responses APIs

## What it is

OpenAI's current primary API. It generalises "chat" into something closer to
"**agent turn**": one call can produce reasoning, hosted-tool calls, function calls
and text, and it can carry conversation state on the server.

```python
res = client.responses.create(
    model="gpt-4.1-mini",
    instructions="You are terse.",
    input="What's new in Postgres 17?",
    tools=[{"type": "web_search"}],
)
print(res.output_text)
```

## What's actually different

### 1. `output` is a list of typed items

```python
for item in res.output:
    item.type   # "reasoning" | "message" | "function_call" | "web_search_call" | ...
```

`output_text` is a convenience that concatenates the text parts. When you build
agents, you iterate `output` and handle each item type.

### 2. Server-side conversation state

```python
second = client.responses.create(
    model=..., input="and before that?", previous_response_id=first.id
)
```

You stop shipping history. (You still pay input tokens for it — it saves bandwidth
and bookkeeping, not money.) There's also a `conversations` API for explicit
multi-turn objects.

### 3. Hosted tools

Tools OpenAI runs for you, no implementation required:

- `{"type": "web_search"}`
- `{"type": "file_search", "vector_store_ids": [...]}` — managed RAG
- `{"type": "code_interpreter"}` — sandboxed Python
- `{"type": "image_generation"}`
- `{"type": "computer_use_preview"}`
- `{"type": "mcp", ...}` — connect a remote MCP server directly (topic 15)

This is the biggest practical reason to prefer Responses: `file_search` is a working
RAG stack in one parameter.

### 4. Reasoning items are first-class

For reasoning models, `reasoning={"effort": "low"|"medium"|"high"}` and the
encrypted reasoning item can be passed back on the next call so the model keeps its
chain of thought across tool calls. This measurably improves multi-step tool use.

### 5. Structured output via `.parse()`

```python
res = client.responses.parse(model=..., input=..., text_format=MyModel)
res.output_parsed   # typed instance
```

## Parameter map from Chat Completions

| Chat Completions | Responses |
|---|---|
| `messages=[{system}, ...]` | `instructions=` + `input=` |
| `max_tokens` | `max_output_tokens` |
| `response_format` | `text.format` |
| `tools[].function.name` | `tools[].name` (flatter) |
| `choices[0].message.content` | `output_text` |
| `usage.prompt_tokens` | `usage.input_tokens` |
| resend history | `previous_response_id` |

## Streaming

Semantic events instead of raw deltas: `response.created`,
`response.output_text.delta`, `response.function_call_arguments.delta`,
`response.completed`. Much easier to drive a UI from.

## When to use which

- **Responses** — new OpenAI work, agents, hosted tools, reasoning models.
- **Chat Completions** — portability across providers, local models, existing
  ecosystem tooling.

Anthropic's `messages` and Gemini's `generate_content` are their equivalents of a
"responses-shaped" API; the concepts transfer.

## Gotchas

- `previous_response_id` requires `store=True` (the default) — with `store=False`
  there's nothing to continue from.
- Stored responses live on OpenAI's servers; check that against your data policy.
- Hosted tools bill separately from tokens.
- Not all models support all hosted tools; a 400 here usually means unsupported
  combination, not bad syntax.
- Azure OpenAI's support for Responses lags the direct API.

## Try it yourself

Run the example: output-item iteration, `previous_response_id`, semantic streaming,
a hosted web-search tool, reasoning effort, and a side-by-side of the same task
written in both APIs.
