# Hugging Face Inference

## What it is

Hugging Face gives you three different things that people all call "HF inference":

| Option | What it is | Use when |
|---|---|---|
| **Inference Providers** (router) | HF proxies your call to Together, Fireworks, Groq, Replicate, Cerebras… under one token | you want many open models behind one key |
| **Inference Endpoints** | a dedicated, autoscaling deployment of one model on your own infra/cloud | production, predictable latency, private weights |
| **Local `transformers`** | you download weights and run them yourself | offline, research, full control |

The modern client for the first two is `huggingface_hub.InferenceClient`, and it
also exposes an **OpenAI-compatible** route.

## Inference Providers (the easy path)

```python
from huggingface_hub import InferenceClient

client = InferenceClient(api_key=os.environ["HF_TOKEN"])   # provider auto-selected

out = client.chat_completion(
    model="meta-llama/Llama-3.3-70B-Instruct",
    messages=[{"role": "user", "content": "hi"}],
    max_tokens=200,
)
print(out.choices[0].message.content)
```

Or through the OpenAI SDK:

```python
client = OpenAI(base_url="https://router.huggingface.co/v1",
                api_key=os.environ["HF_TOKEN"])
```

You can pin a provider (`provider="together"`) or let HF route. Billing goes
through HF.

## Beyond chat: the task APIs

This is HF's real differentiator — thousands of specialised models behind simple
task methods:

```python
client.feature_extraction(...)        # embeddings
client.zero_shot_classification(...)  # classify with arbitrary labels
client.sentence_similarity(...)
client.summarization(...)
client.token_classification(...)      # NER
client.automatic_speech_recognition(...)
client.image_to_text(...) / text_to_image(...)
client.text_ranking(...)              # cross-encoder reranking
```

For RAG work, `feature_extraction` (embeddings) and `text_ranking` (rerankers) are
the two you'll reach for most — they're often the cheapest way to get a good
embedding or reranker model without hosting it.

## Inference Endpoints (the production path)

You pick a model, hardware and scaling policy; HF gives you a dedicated URL. Then:

```python
client = InferenceClient(base_url="https://xxxx.endpoints.huggingface.cloud")
```

Scale-to-zero saves money but adds cold-start latency — fine for batch, not for
interactive.

## Local for free

`sentence-transformers` (built on HF) runs embedding and reranker models on your
laptop with no API key at all. Most examples in topics 10 and 12 of this repo use
that, so they cost nothing to run.

## Gotchas

- **Cold starts.** Serverless/scale-to-zero models return 503 "loading" — retry
  with backoff, or use a warm endpoint.
- Not every model supports every task; capability varies per provider.
- Model licences vary (some gated, some non-commercial). Check before shipping.
- Output shapes differ between task APIs — read the return types, don't assume.
- The old `InferenceApi` and free "serverless inference API for everything" are
  gone; use `InferenceClient` + Providers.

## Try it yourself

Run the example: chat via the router, embeddings, zero-shot classification, and
cross-encoder reranking — plus the same embedding computed locally with
`sentence-transformers` so you can compare.
