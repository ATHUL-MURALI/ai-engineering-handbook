# Output Constraints

## What it is

Rules that bound *what the output may look like*: length, format, allowed values,
language, what must be omitted. Constraints are how you make model output safe to
put on a screen or into a database.

## The five constraints worth writing every time

1. **Length** — "at most 3 bullets, ≤ 15 words each". Give a number, not "brief".
2. **Enum** — "status is exactly one of: `open`, `pending`, `closed`".
3. **Format** — "ISO-8601 dates", "E.164 phone numbers", "no markdown".
4. **Refusal / null path** — "if unknown, output `null`" or a fixed sentence.
   Without this, the model fills gaps by inventing.
5. **Forbidden content** — "no apologies, no restating the question, no
   'As an AI'".

## Soft vs hard constraints

| | Enforced by | Reliability |
|---|---|---|
| Soft | prompt wording | high but not guaranteed |
| Hard | `response_format` / JSON Schema, `max_tokens`, stop sequences, grammars | guaranteed by the decoder |
| Hard | your own validation code + retry | guaranteed |

**Rule of thumb:** anything your code depends on must be a hard constraint. Use
prompt wording for taste (tone, length), schemas for shape, and validation for
business rules.

## Useful hard levers at the API level

- `response_format` / structured outputs → shape is guaranteed.
- `max_tokens` / `max_output_tokens` → a ceiling, but it *truncates*; it doesn't
  make the model concise. Ask for brevity in the prompt too.
- `stop` sequences → cut generation at a marker.
- `temperature=0` → makes constrained tasks repeatable.
- `logit_bias` (OpenAI chat/completions) → ban or force specific tokens.

## Length constraints that actually work

Models count words badly. What works:

- Give a **range** ("2–4 bullets"), not an exact count.
- Constrain **structure** instead of words ("one sentence per bullet").
- For hard limits, truncate in code and note it, rather than trusting the model.

## Gotchas

- `max_tokens` too low = mid-sentence cut-off, and with JSON output = invalid JSON.
  Always leave headroom.
- Stacking 15 constraints makes the model drop some. Prioritise, and validate the
  ones that matter.
- "Do not mention X" sometimes makes X *more* likely (the model has to represent
  it). Prefer stating what to write instead.

## Try it yourself

Run the example: an unconstrained answer, a soft-constrained answer, and a
hard-constrained one with schema + validation + retry. Compare lengths and shapes.
