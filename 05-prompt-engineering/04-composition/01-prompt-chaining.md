# Prompt Chaining

## What it is

Splitting one hard task into a **sequence of prompts**, where each step's output is
the next step's input. Instead of "read this contract and write a client email",
you do: extract terms → assess risk → draft email → tighten tone.

```
input ──▶ [extract] ──▶ [assess] ──▶ [draft] ──▶ [polish] ──▶ output
```

## Why chaining beats one mega-prompt

- **Each step is simple**, so each step is accurate. Errors don't compound inside
  one generation.
- **Each step is testable** on its own. You can build a fixture set per step.
- **Each step can use a different model.** Extraction on a cheap model, drafting on
  a strong one. Big cost win.
- **Structured hand-offs.** Step 1 returns a Pydantic object, so step 2 receives
  data, not prose to re-parse.
- **You can inspect and fix mid-chain**, log per step, and cache per step.

## Chain shapes

| Shape | When |
|---|---|
| Sequential | later steps need earlier results |
| Parallel (fan-out/fan-in) | independent sub-analyses, then merge |
| Conditional / router | pick the next step from a classification |
| Loop (generate → critique → revise) | quality matters more than latency |

Note that this is exactly what LangChain's LCEL (`a | b | c`) and LangGraph's nodes
and edges formalise — topics 7 and 8. Learn the pattern here in plain Python first.

## Cost of chaining

- **Latency adds up.** 4 sequential calls ≈ 4× the wait. Parallelise whatever is
  independent, and stream the final user-facing step.
- **Token cost** can go either way: more calls, but each with a smaller prompt.
  Usually cheaper than one giant prompt with everything.
- **Error handling** must be per step. One step returning garbage should not silently
  poison the chain — validate between steps.

## Rule of thumb

Chain when the task has **distinct phases with different success criteria**. Don't
chain when a single well-structured prompt already works — you'd be paying latency
for nothing.

## Gotchas

- Don't pass prose between steps if you can pass a schema.
- Watch for "telephone game" drift: each step paraphrases, meaning erodes. Pass the
  original source alongside intermediate results when fidelity matters.
- Log the input/output of every step. Debugging a chain blind is miserable.

## Try it yourself

Run the example: a 4-step contract-to-email chain with typed hand-offs, timing per
step, and a parallel variant. Then swap step 1 to a cheaper model and compare.
