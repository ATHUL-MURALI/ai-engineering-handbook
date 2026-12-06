# Query Rewriting

## What it is

Transforming the user's raw message into a better query **before** you use it —
for retrieval, for search, or for the model itself. Users write "what about the
other one?" and "cant login help". Neither is a good search query.

## Five rewrites worth knowing

| Rewrite | Input | Output |
|---|---|---|
| **Contextualisation** | "and the EU one?" (+history) | "What is the data-residency policy for the EU region?" |
| **Normalisation** | "cant login help!!" | "unable to log in, troubleshooting steps" |
| **Expansion** | "k8s oom" | "Kubernetes pod OOMKilled memory limit troubleshooting" |
| **Decomposition** | "compare A and B on price and latency" | 2–4 focused queries |
| **HyDE** | "how do refunds work?" | a *hypothetical answer paragraph* used as the search text |

The first two are near-mandatory for any chat-with-your-docs product. The rest are
retrieval optimisations covered in topics 9 and 12.

## Why the history-aware rewrite is the important one

Vector search has no memory. If the user's third message is "and for annual
plans?", embedding that string retrieves nothing useful. So:

```
Given the conversation and the latest message, write a single standalone
search query. Resolve all pronouns and references. If the latest message is
already standalone, return it unchanged. Output the query only.
```

This one prompt fixes the most common RAG failure in production chat.

## Keep the original

Always retrieve with the rewrite but **answer using the original question**. The
rewrite is a search artifact; the user's actual words carry intent and tone the
rewrite drops. Log both.

## Guardrails

- **Don't answer the question during the rewrite.** Constrain output to a query.
- **Detect "no rewrite needed"** and skip the call — saves latency on most turns.
- **Cap length.** A rewrite that balloons to a paragraph hurts keyword search.
- **Never let the rewriter invent entities.** "the EU one" must not become
  "the EU GDPR Article 44 policy" if that phrase appears nowhere.

## Where it runs

A small fast model (`gpt-4.1-mini`, `claude-haiku`, Groq Llama) is ideal: the task
is easy, latency is user-visible, and it runs on every turn.

## Gotchas

- Rewriting away domain jargon can *hurt* — "OOMKilled" is the exact keyword that
  matches the doc. Expansion should add terms, not replace them.
- A rewrite chain plus retrieval plus generation is three calls of latency. Stream
  the final answer so it feels fast.
- Rewrites are a prompt-injection surface too: user text goes into a prompt whose
  output steers your retrieval.

## Try it yourself

Run the example: a 3-turn conversation where turn 3 is meaningless standalone. It
shows retrieval with the raw query vs the rewritten one, plus expansion and HyDE.
