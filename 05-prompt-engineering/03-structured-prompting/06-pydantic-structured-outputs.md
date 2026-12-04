# Pydantic Structured Outputs

## What it is

Using Pydantic v2 models as the **single source of truth** for LLM output: the model
generates the schema, enforces the shape, validates the values, and gives you a
typed Python object. One class, four jobs.

```python
class Answer(BaseModel):
    verdict: Literal["yes", "no", "unclear"]
    confidence: float = Field(ge=0, le=1)
    citations: list[int]

res = client.responses.parse(model=..., input=..., text_format=Answer)
answer: Answer = res.output_parsed     # typed, validated
```

## Why Pydantic and not plain dicts

- **Editor + type checker support** — `answer.verdict` autocompletes; typos fail
  before runtime.
- **Validators** for the rules JSON Schema strict mode can't express.
- **Coercion** — `"3"` → `3`, `"2026-03-01"` → `date`.
- **One definition, many consumers** — the same model is your FastAPI response
  model, your DB row shape and your LLM schema.

## The pattern that scales

```python
class ExtractedInvoice(BaseModel):
    model_config = ConfigDict(extra="forbid")   # -> additionalProperties: false

    vendor: str = Field(description="Legal entity name as printed.")
    total: Decimal
    currency: Annotated[str, StringConstraints(min_length=3, max_length=3)]

    @field_validator("currency")
    @classmethod
    def upper(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def lines_sum_to_total(self) -> "ExtractedInvoice":
        if abs(sum(li.amount for li in self.line_items) - self.total) > 1:
            raise ValueError("line items do not sum to total")
        return self
```

`field_validator` cleans values. `model_validator(mode="after")` enforces
cross-field logic. Both run *after* the model returns — so wrap the call in a
**validate-and-retry** loop and feed the `ValidationError` back as a correction
message. That loop is the whole trick to reliable extraction.

## Descriptions are your prompt

`Field(description=...)` lands in the JSON Schema and is read by the model. Put the
per-field instruction there rather than in the system prompt — it sits right next
to the field the model is generating.

## Works everywhere

- **OpenAI**: `client.responses.parse(..., text_format=Model)`
- **Anthropic**: tool with `input_schema=Model.model_json_schema()`, then
  `Model.model_validate(block.input)`
- **Gemini**: `config={"response_schema": Model, "response_mime_type": "application/json"}`
- **LangChain**: `llm.with_structured_output(Model)`
- **Tool calling**: the same model describes a tool's arguments (topic 14)

## Gotchas

- Don't use `Decimal` with strict schemas — providers emit `number`. Take `float`
  and convert, or accept `str` and parse.
- `Optional[X]` with a default is not "omit the key" under strict mode; it becomes
  nullable-and-required. Design for `X | None`.
- Recursive models (a tree) often exceed provider nesting limits — flatten with ids.
- Huge enums (500 values) blow up the schema. Retrieve candidates first, then pass a
  short enum.

## Try it yourself

Run the example: a validated extraction with a deliberately inconsistent invoice so
the retry loop fires. Then add a field validator that rejects future dates.
