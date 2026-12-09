# Long-Context Prompting

## What it is

Prompting when the input is genuinely large — a 200-page contract, 500 log lines, a
whole codebase, 100 retrieved chunks. Models now advertise 200k–2M token windows,
but *using* the window well is a separate skill from *having* it.

## The core empirical finding: lost in the middle

Accuracy at retrieving a fact from a long context is high at the **start**, high at
the **end**, and measurably lower in the **middle**. Modern models are better than
the 2023 versions but the U-shape persists.

Practical consequences:

1. Put instructions **first**.
2. Put the question **last** (right before generation).
3. Put the most important documents at the **edges** of the context block, filler in
   the middle. Reranking then ordering matters.
4. If you can only pass 10 of 50 chunks, passing 10 good ones beats passing 50.

## Techniques that reliably help

- **Index the content.** Number the sections/documents and require citations
  (`[doc 7]`). Forced citation makes the model actually look, and gives you a
  verification hook.
- **Ask for the evidence before the answer.** "First quote the sentences you will
  rely on, then answer." Costs tokens; large accuracy gain on long inputs.
- **Re-state the instructions after the data** for very long inputs. Cheap, and it
  fights instruction decay.
- **Chunk-and-map** (map-reduce) when the task is exhaustive ("find every clause
  mentioning liability"). One pass per chunk, then merge. A single long-context call
  will miss items; a map-reduce won't.
- **Hierarchical summarisation** for "summarise this book": summarise chunks,
  then summarise the summaries.
- **Structured output** so the model must produce one row per finding, which
  discourages "several other clauses also apply".

## When to use long context vs RAG

| | Long context | RAG |
|---|---|---|
| Corpus fits in the window | ✅ simpler | ❌ overkill |
| Corpus is huge / changes often | ❌ | ✅ |
| Need exhaustive coverage of one doc | ✅ (map-reduce) | ❌ chunks miss things |
| Need cheap, low latency at scale | ❌ | ✅ |
| Need citations to source files | either | ✅ natural |

They compose: retrieve broadly, then pass a lot of context to a long-context model.
That's the modern default.

## Cost and latency reality

Input tokens dominate cost in long-context work. A 150k-token prompt on a frontier
model is expensive and slow to first token. Mitigations:

- **Prompt caching** for a static document across many questions — this is the
  single biggest lever.
- Cheap model for map steps, strong model for the reduce step.
- Batch API for offline work.

## Gotchas

- "It fits in the window" ≠ "the model will use all of it". Test recall with a
  needle-in-a-haystack probe on *your* data.
- Repeated near-duplicate chunks make the model over-weight that content.
- Very long outputs get truncated silently by `max_output_tokens`; for exhaustive
  extraction, paginate the output too.
- Reasoning models spend extra hidden tokens; long input + long reasoning can hit
  limits unexpectedly.

## Try it yourself

Run the example: a needle-in-a-haystack test at three positions (start/middle/end),
then the same task with citations-first and with map-reduce, so you can compare
recall on identical data.
