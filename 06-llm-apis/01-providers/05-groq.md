# Groq

## What it is

An inference provider, not a model lab. Groq runs **open-weight models** (Llama,
Mixtral, Qwen, Kimi, GPT-OSS, Whisper…) on custom LPU hardware and serves them
extremely fast — hundreds to thousands of output tokens per second. Their API is
**OpenAI-compatible**, so adopting it is a base-URL change.

## Why you'd use it

- **Latency-critical steps.** Query rewriting, routing, classification, guardrail
  checks — things that run on every request and must be invisible.
- **Agent loops.** An agent that makes 8 sequential calls feels completely
  different at 20 ms/token vs 200 ms/token.
- **Cheap high-volume work.** Open models at low per-token prices.
- **Whisper** transcription at very high speed.

## Two ways to call it

```python
# 1. Native SDK
from groq import Groq
client = Groq()                       # GROQ_API_KEY
res = client.chat.completions.create(
    model="llama-3.3-70b-versatile",
    messages=[{"role": "user", "content": "hi"}],
)

# 2. OpenAI SDK pointed at Groq -- zero new dependencies
from openai import OpenAI
client = OpenAI(base_url="https://api.groq.com/openai/v1",
                api_key=os.environ["GROQ_API_KEY"])
```

Option 2 is the practical one: your provider abstraction already speaks OpenAI, so
Groq becomes a config entry.

## What's supported

- Chat completions, streaming, JSON mode, tool calling, vision (on vision models),
  Whisper audio transcription/translation, batch.
- `service_tier` for throughput control on some plans.

## What's different from OpenAI

- **Model catalogue moves.** Open models get added and retired quickly — pin ids
  and monitor deprecations. This is the main operational cost of using Groq.
- No proprietary frontier models. For the hardest reasoning you'll still route to
  a frontier provider.
- Structured-output support is JSON-mode-plus-schema on some models rather than
  the strict decoder guarantee; validate with Pydantic and retry.
- Rate limits are per-model and can be tight on free tiers.

## The pattern to internalise: tiered routing

```
fast/cheap  -> Groq open model      (classify, rewrite, route, extract)
strong      -> frontier model       (final answer, hard reasoning)
```

Most production systems save a large fraction of cost and latency this way, because
most calls in a pipeline are easy calls.

## Gotchas

- A retired model id returns a 404 in production; keep a fallback chain.
- Very fast token output can outpace your UI — batch your SSE flushes.
- Open models follow complex instructions less reliably than frontier ones. Keep
  their prompts short and their output schemas small.
- Don't put your only guardrail on a model whose id may disappear next quarter.

## Try it yourself

Run the example: the same call via the Groq SDK and via the OpenAI SDK, a
tokens/second measurement against a frontier model, tool calling, and a
tiered-routing function.
