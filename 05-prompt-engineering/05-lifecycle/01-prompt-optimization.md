# Prompt Optimization

## What it is

Improving a prompt **against a measurement**, not against a feeling. Without an
eval set, "prompt optimization" is just fiddling.

The loop:

```
1. Build a small eval set (20-50 labelled cases, including your known failures).
2. Pick a metric (exact match / schema-valid / LLM judge score / cost / latency).
3. Score the current prompt -> baseline.
4. Change ONE thing.
5. Re-score. Keep it if it wins on the metric, revert otherwise.
```

## Building the eval set (the part people skip)

- 20 cases is enough to start. 5 easy, 10 typical, 5 nasty.
- Every production bug becomes a new eval case. That is how the set earns its keep.
- Store it as JSONL next to the prompt: `{"input": ..., "expected": ...}`.
- For open-ended output, "expected" can be a rubric, scored by an LLM judge.

## What to try, roughly in order of payoff

1. **Add an escape hatch** ("output `unknown` if unsure") — kills hallucinated
   labels.
2. **Enforce a schema** — eliminates format failures entirely.
3. **Define the ambiguous terms** in your label set or rules.
4. **Add 3–5 few-shot examples** covering your actual failures.
5. **Add explicit steps** for multi-part tasks.
6. **Set `temperature=0`** for anything deterministic.
7. **Try a stronger model** — sometimes the cheapest fix in engineer-hours; then
   try to walk back down to a cheaper one once the prompt is good.
8. **Split the task** (chaining) if one prompt keeps trading one failure for
   another.

Only after all that: reword sentences.

## Metrics you can actually compute

| Task | Metric |
|---|---|
| Classification | accuracy, per-class F1, confusion matrix |
| Extraction | field-level exact match, schema validity |
| RAG answers | groundedness / citation precision, answer relevance |
| Free text | pairwise LLM judge (A vs B), win rate |
| Always | tokens in/out, cost per call, p95 latency |

## Automated prompt optimization

Tools exist (DSPy, OPRO-style loops, LangSmith's prompt canvas) that let a model
propose prompt variants and select by score. They work — but only because they have
an eval set. Build the set first; the optimiser is the easy part.

## Gotchas

- **Overfitting to 10 cases.** Hold out a test slice you don't tune against.
- **Changing two things at once** — you learn nothing.
- Judge models are biased toward longer, more confident answers. Randomise A/B
  order and don't reveal which variant is "new".
- Don't optimise quality while ignoring cost/latency; record all three per run.

## Try it yourself

Run the example: a tiny eval harness scoring three prompt variants on a labelled
set, printing accuracy, cost and latency per variant, plus a per-class breakdown.
