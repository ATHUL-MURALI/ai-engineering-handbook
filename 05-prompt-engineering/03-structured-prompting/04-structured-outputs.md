# Structured Outputs

## What it is

A provider feature that makes the model's output **provably** match a JSON Schema.
Not "please return JSON" — the decoder is constrained so invalid tokens cannot be
generated. You get parseable JSON on the first try, every time.

## The three generations of this idea

1. **Ask nicely** — "reply with JSON". Fails a few percent of the time: markdown
   fences, trailing commas, extra prose, truncation.
2. **JSON mode** — `response_format={"type": "json_object"}`. Guarantees *valid
   JSON*, but not *your* JSON. Fields can still be missing or renamed.
3. **Structured outputs** — `response_format={"type":"json_schema", "strict":true}`
   or the SDK's `.parse()` with a Pydantic model. Guarantees valid JSON **that
   matches your schema**. This is what you should use.

## OpenAI (Responses API, current style)

```python
class Invoice(BaseModel):
    vendor: str
    total: float

res = client.responses.parse(
    model="gpt-4.1-mini",
    input=text,
    text_format=Invoice,          # <- Pydantic model
)
invoice = res.output_parsed       # already an Invoice instance
```

## Anthropic

Same idea, same door: `client.messages.parse(..., output_format=Invoice)` and read
`msg.parsed_output`. (Older tutorials force a tool call with `tool_choice` to get JSON —
that trick is obsolete, and the newest models reject forced tool choice outright.)

## Gemini

`config={"response_mime_type": "application/json", "response_schema": Model}`.

## What "strict" costs you

Strict schemas restrict what JSON Schema features you may use. Commonly
unsupported: `minLength`, `pattern`, `oneOf` at the root, open-ended
`additionalProperties: true`, recursion depth limits. Rule of thumb:

- Shape (fields, types, enums, arrays, nesting) → the schema.
- Value rules (regex, ranges, cross-field logic) → validate in Python after
  parsing, and retry with the error message.

## Refusals and edge cases

- The model may still **refuse**; SDKs surface that separately from the parse.
- Output can still be **truncated** by `max_output_tokens` → the JSON is cut off.
  Check the finish reason.
- Optional fields: use `field: str | None = None`. Under strict mode, make
  everything required and use nullable types instead of omitting keys.

## Gotchas

- Don't also ask for markdown fences in the prompt; you'll confuse the model.
- Enums beat free strings: `Literal["open","closed"]` removes a whole class of bugs.
- Keep schemas flat-ish. Deep nesting costs accuracy on the *content* even when the
  shape is guaranteed.
- Descriptions in the schema are read by the model — use them as micro-prompts.

## Try it yourself

Run the example: the same extraction three ways (ask nicely → JSON mode →
structured outputs), with a deliberately messy invoice.
