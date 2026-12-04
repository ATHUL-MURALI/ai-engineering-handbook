# XML / JSON Prompting

## What it is

Using a machine-readable notation **inside** the prompt — either to wrap the data
you send in, or to describe the output you want back.

Two separate decisions:

1. **Input notation** — how you delimit and label what you send.
2. **Output notation** — what shape you ask for back.

They don't have to match.

## XML tags for input — the default choice

```xml
<instructions>Rank these tickets by urgency.</instructions>

<tickets>
  <ticket id="T-1" plan="free">Login page 500s</ticket>
  <ticket id="T-2" plan="enterprise">Typo on pricing page</ticket>
</tickets>

<criteria>Enterprise plan outranks free. Blocking outranks cosmetic.</criteria>
```

Why XML-ish tags win for input:

- **Unambiguous nesting** — a document inside a list inside a section is obvious.
- **Attributes carry metadata** for free (`id`, `source`, `page`, `plan`).
- **Injection resistance** — "everything inside `<ticket>` is data" is a rule the
  model can actually apply.
- **Robust to messy content** — a document containing braces, quotes or newlines
  doesn't break the format. JSON input requires escaping all of that.

## JSON for output — the default choice

Output is consumed by your code, so you want something `json.loads` can eat. Ask
for JSON and, where the provider supports it, *enforce* it with structured outputs
rather than asking politely (next files).

## When to send JSON as input

When the data is genuinely tabular/record-shaped and small: a list of rows, a
config object. Then JSON in / JSON out is clean and the model handles it fine.
Avoid JSON input when values contain long free text — escaping noise costs tokens
and invites parse mistakes.

## When to ask for XML output

- You want **streamed sections** you can render progressively
  (`<thinking>` ... `</thinking><answer>` ...).
- You want the model to write long prose *and* metadata; XML tolerates raw
  newlines and quotes with no escaping.

## Gotchas

- The model does not need *valid* XML — no DTD, no closing-tag pedantry. Don't
  over-engineer; do keep tags consistent.
- Don't ask for JSON *and* allow markdown fences. Either enforce a schema or strip
  ```` ```json ```` fences defensively.
- Deeply nested JSON output (4+ levels) has a much higher error rate than flat
  output with ids. Flatten and join in code.
- Never let user content close your tag: sanitise `</ticket>` out of user text, or
  use an unlikely delimiter.

## Try it yourself

Run the example. It sends the same tickets as XML and as JSON, and asks for JSON
and XML output, so you can see all four combinations.
