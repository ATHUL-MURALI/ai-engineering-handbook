# Batch APIs

## What it is

Submit thousands of requests as one file, get results back within a **service window
(typically up to 24 h)** at roughly **50% of the token price**, and outside your
normal rate limits.

Available on OpenAI (`client.batches`), Anthropic (`client.messages.batches`), Azure
OpenAI, Gemini and Groq.

## When to use it

Anything where nobody is waiting:

- Backfilling classifications/tags over a whole table.
- Generating embeddings for an initial corpus load.
- Running evals over a large test set.
- Nightly summarisation, enrichment, translation.
- Synthetic data generation.

**Rule of thumb:** if latency is measured in hours and volume in thousands, batch it.
Half price and no rate-limit fighting is a big deal at scale.

## OpenAI shape

1. Write **JSONL**, one request per line, each with a `custom_id` you choose:

```json
{"custom_id": "ticket-1", "method": "POST", "url": "/v1/responses",
 "body": {"model": "gpt-4.1-mini", "input": "..."}}
```

2. Upload with `purpose="batch"`.
3. `client.batches.create(input_file_id=..., endpoint="/v1/responses",
   completion_window="24h")`.
4. Poll `client.batches.retrieve(id).status`:
   `validating → in_progress → finalizing → completed` (or `failed`, `expired`,
   `cancelled`).
5. Download `output_file_id` (and `error_file_id`) — also JSONL, **order not
   guaranteed**, so join on `custom_id`.

## Anthropic shape

Same idea, nicer ergonomics: pass request objects directly (no file upload), poll
`processing_status`, then stream results with
`client.messages.batches.results(batch_id)` which yields per-request
`succeeded`/`errored`/`canceled`/`expired` results.

## Design rules

- **`custom_id` is your primary key.** Make it your DB row id. Never rely on order.
- **Partial success is normal.** Expect an error file. Build a retry lane for
  failures rather than re-running the whole batch.
- **Idempotency.** A batch may be re-run after a crash; writing results should be an
  upsert keyed on `custom_id`.
- **Chunk large jobs.** Providers cap requests per batch and file size. 10k–50k
  requests per batch is a practical unit; it also limits blast radius.
- **Checkpoint the batch id** in your database the moment you create it, or you'll
  lose track of an in-flight job across a deploy.
- Structured outputs work in batch — use them, since you can't eyeball 50k results.

## Cost model

Batch discount stacks with cheap-model choice: a small model in batch can be ~10–20×
cheaper than a frontier model in real time. Prompt caching generally does **not**
apply inside batch, so don't count on it.

## Gotchas

- Expiry: unfinished requests at the window's end come back as `expired` and are not
  billed — you must resubmit them.
- You can't stream, and you can't interact mid-flight (only cancel).
- Embeddings batch through the same mechanism (`/v1/embeddings`) — often the cheapest
  way to vectorise a big corpus.
- Don't batch anything a user is waiting on. Ever.

## Try it yourself

Run the example: it builds a JSONL file, submits a small batch, polls with backoff,
downloads and joins results by `custom_id`, reports errors — and includes the
Anthropic version and a cost comparison against real-time.
