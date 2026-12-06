# Prompt Decomposition

## What it is

Breaking a **question** into sub-questions that can each be answered
independently, then composing the answers. Chaining splits the *pipeline*;
decomposition splits the *problem*.

> "Which of our EU enterprise customers churned last quarter and what did they
> complain about most?"

decomposes into:

1. Which customers are EU + enterprise?
2. Which of those churned in Q2 2026?
3. What complaints exist for those customers?
4. What is the most common complaint theme?

Steps 1–3 are lookups. Step 4 is synthesis. A single prompt would try to do all
four at once and get one of them wrong.

## Static vs dynamic decomposition

- **Static** — you, the developer, know the sub-questions in advance and hard-code
  them. Predictable, testable, cheap. Prefer this when the task shape is fixed.
- **Dynamic** — an LLM planner call produces the sub-question list at runtime.
  Necessary for open-ended questions. This is the "planner" of agent design
  (topic 13) and LangGraph's plan-and-execute pattern (topic 8).

## The three-phase shape

```
PLAN     one call: "list the sub-questions needed, as JSON"
SOLVE    one call per sub-question (parallel where independent)
COMPOSE  one call: "answer the original question using these findings"
```

Mark dependencies in the plan (`depends_on: [1]`) so you can parallelise the
independent ones and still respect ordering.

## When decomposition helps most

- Multi-hop questions ("the manager of the person who filed ticket X").
- Comparisons ("how do A, B and C differ on price, latency and support?") — one
  sub-question per cell often beats one prompt for the whole table.
- Anything where the model currently answers *part* of the question and ignores the
  rest. That symptom is decomposition's calling card.

## Composition step matters

Give the composer:

- the original question verbatim,
- the sub-answers with their ids,
- and an instruction to say what is *missing* rather than papering over gaps.

## Gotchas

- Over-decomposition: 12 sub-questions for a simple query = 12× cost and worse
  answers. Cap the plan length (3–6).
- Sub-answers can contradict each other. The composer must be told to surface
  conflicts, not average them.
- Dynamic planners hallucinate sub-questions that can't be answered with available
  tools/data. Constrain the planner to a known capability list.

## Try it yourself

Run the example: a dynamic planner produces a dependency-aware plan, independent
sub-questions run in parallel, then a composer answers. Then set `MAX_SUBQ = 2` and
watch the answer get worse.
