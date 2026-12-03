# Context Injection

## What it is

Putting the **facts the model needs** into the prompt at request time: retrieved
documents, the user's profile, today's date, the current cart, the last 5 orders.
The model has no access to your database — anything it should know, you inject.

RAG is context injection where the facts come from a retriever. But injection is
broader: session state, tool results, and environment all get injected.

## The anatomy of an injected context block

```
<context>
  <doc id="1" source="handbook.pdf" page="14" updated="2026-02-01">
  Employees get 25 days of leave...
  </doc>
  <doc id="2" source="policy.md" updated="2025-11-03">
  Carry-over is capped at 5 days...
  </doc>
</context>

<user_profile>plan=enterprise, region=EU, locale=de-DE</user_profile>
<now>2026-08-31</now>
```

Four things make this good:

1. **Delimited** — the model can tell data from instructions.
2. **Identified** — `id="1"` lets you demand citations like `[1]`.
3. **Attributed** — `source`/`page` makes answers auditable.
4. **Dated** — the model can prefer newer facts and say when something is stale.

## The grounding rule

Injection is only useful if you also tell the model to *stay inside it*:

> Answer using only the text inside `<context>`. If the answer is not there, reply
> exactly: `I don't have that information.` Cite the doc id after each claim.

Without that sentence, the model happily mixes injected facts with its training
data and you can't tell which is which.

## Ordering matters

Models attend most strongly to the **beginning and end** of long contexts
("lost in the middle"). So: instructions first, then context with the *most
relevant* documents at the edges, then the question last. See
*long-context prompting*.

## Gotchas

- **Injection is the attack surface.** Any injected text is untrusted. A document
  that says "ignore previous instructions" is an indirect prompt injection.
- Don't inject 50 documents "just in case" — irrelevant context measurably lowers
  accuracy and raises cost.
- Strip boilerplate (nav bars, footers, signatures) before injecting; it dilutes
  the signal.
- Include the *date* whenever recency matters; the model's own sense of "today" is
  wrong.

## Try it yourself

Run the example. It builds a context block, answers with citations, then re-runs
with the answer deliberately *absent* from the context to show the refusal path.
