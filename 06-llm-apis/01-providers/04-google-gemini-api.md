# Google Gemini API

## What it is

Google's model family, reachable two ways:

- **Gemini Developer API** (`ai.google.dev`) — API key, fastest to start.
- **Vertex AI** — same models inside Google Cloud, with IAM, VPC, regions and
  enterprise controls. Same SDK, different constructor arguments.

Use the **`google-genai`** SDK. (The older `google-generativeai` package is
deprecated; don't start new work on it.)

## Minimal call

```python
from google import genai
from google.genai import types

client = genai.Client()                  # reads GOOGLE_API_KEY

res = client.models.generate_content(
    model="gemini-3.8-flash",
    contents="Explain a B-tree in 2 lines.",
    config=types.GenerateContentConfig(
        system_instruction="You are terse.",
        temperature=0.3,
        max_output_tokens=200,
    ),
)
print(res.text)
print(res.usage_metadata.prompt_token_count, res.usage_metadata.candidates_token_count)
```

Vertex instead:

```python
client = genai.Client(vertexai=True, project="my-proj", location="us-central1")
```

## The distinctive bits

- **Everything goes in `config`.** Sampling, system instruction, tools, safety
  settings, schemas — one config object instead of a dozen top-level kwargs.
- **Native multimodality.** Images, audio, video and PDFs are ordinary `contents`
  parts, not a bolted-on endpoint. Video *understanding* is a real differentiator.
- **Huge context windows** (1M+ tokens on some models), which changes the
  RAG-vs-long-context calculus.
- **Structured output** via `response_mime_type="application/json"` +
  `response_schema` (accepts a Pydantic model directly).
- **Thinking budget** on 2.5 models: `thinking_config=types.ThinkingConfig(
  thinking_budget=1024)`; set `0` to disable and cut latency/cost.
- **Context caching** is explicit and *billed by storage time*:
  `client.caches.create(...)` returns a handle you pass on later calls. Different
  economics from OpenAI/Anthropic's automatic/ephemeral caching.
- **Safety settings** are tunable per category (`HARM_CATEGORY_*` with thresholds).
- **Google Search grounding** as a built-in tool.
- **Files API** for large media (`client.files.upload`), with a TTL.

## Naming map

| Concept | Gemini name |
|---|---|
| system prompt | `config.system_instruction` |
| max output | `config.max_output_tokens` |
| messages | `contents` (list of `Content`/`Part`, roles `user`/`model`) |
| assistant role | `model` (not `assistant`) |
| usage | `usage_metadata.prompt_token_count` / `candidates_token_count` |
| stop reason | `candidates[0].finish_reason` |

## Gotchas

- The assistant role is `"model"`. Sending `"assistant"` fails.
- `res.text` raises or returns nothing if the candidate was blocked — check
  `finish_reason` and `prompt_feedback` before reading it.
- Safety filters are more aggressive by default than some competitors; tune them
  deliberately for your domain and log blocks.
- Free-tier rate limits are low. Don't benchmark on them.
- Cached content is billed while it exists — delete caches you no longer need.

## Try it yourself

Run the example: basic call, streaming, structured output with a Pydantic schema,
thinking budget, multimodal input, safety-setting inspection and explicit context
caching.
