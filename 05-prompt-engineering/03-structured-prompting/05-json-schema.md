# JSON Schema

## What it is

A standard vocabulary for describing the shape of JSON. It is the *lingua franca*
between you and every LLM provider: structured outputs, function/tool calling and
MCP tool definitions all speak JSON Schema.

You rarely hand-write it (Pydantic generates it), but you must be able to **read**
it, because that is what the model actually sees.

## The parts you need

```json
{
  "type": "object",
  "properties": {
    "status":   { "type": "string", "enum": ["open", "closed"] },
    "priority": { "type": "integer", "minimum": 1, "maximum": 5 },
    "tags":     { "type": "array", "items": { "type": "string" } },
    "assignee": { "type": ["string", "null"],
                  "description": "null when unassigned" }
  },
  "required": ["status", "priority", "tags", "assignee"],
  "additionalProperties": false
}
```

- `type` — `object`, `array`, `string`, `number`, `integer`, `boolean`, `null`.
- `properties` — the fields of an object.
- `required` — which fields must be present.
- `additionalProperties: false` — no extra keys. **Required by strict mode.**
- `enum` — closed value set. The highest-value keyword for LLM work.
- `items` — element schema for arrays.
- `description` — free text the model reads. Your best lever for accuracy.
- `$defs` + `$ref` — reusable sub-schemas (Pydantic emits these for nested models).

## Strict mode rules (OpenAI structured outputs)

1. Root must be `type: object`.
2. `additionalProperties: false` on every object.
3. **Every** property must be listed in `required` — optionality is expressed as a
   nullable type (`["string","null"]`), not by omission.
4. Unsupported keywords are rejected or ignored: `minLength`, `maxLength`,
   `pattern`, `minimum`/`maximum` (validation-only keywords), `oneOf` at root,
   `default`.
5. Nesting and total property count have limits — keep schemas modest.

So: **shape in the schema, value rules in your code.**

## Descriptions are prompts

This is the highest-leverage trick in the whole topic:

```json
"due_days": {
  "type": ["integer", "null"],
  "description": "Days from invoice receipt until payment is due. Use the number written in the contract; do not compute it. null if absent."
}
```

That description will improve extraction quality more than another paragraph in the
system prompt.

## Gotchas

- Pydantic's default `model_json_schema()` is *not* strict-compatible (optional
  fields, `$defs` with defaults). The OpenAI SDK adapts it for you when you pass
  `text_format=Model`; if you hand-roll the schema, you must adapt it yourself.
- `format: "date-time"` is a hint, not enforcement. Parse and validate.
- Union types (`anyOf`) work but cost accuracy. Prefer a discriminated union with an
  explicit `kind` field.

## Try it yourself

Run the example: it prints the raw JSON Schema Pydantic generates, shows a
hand-written strict schema used directly against the API, and demonstrates a
validation-only keyword being enforced in Python instead.
