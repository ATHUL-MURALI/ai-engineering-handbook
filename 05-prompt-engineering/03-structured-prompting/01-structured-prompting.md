# Structured Prompting

## What it is

Writing the prompt itself as a **structured document** — sections with clear
markers — instead of a paragraph. The model parses structure well, and structure
makes the prompt maintainable for you.

Three common notations:

| Notation | Looks like | Best for |
|---|---|---|
| Markdown headings | `# Task`, `## Rules` | human-readable system prompts |
| XML-ish tags | `<rules>...</rules>` | wrapping data, nesting, extraction |
| Key: value blocks | `Audience: CFO` | short config-like parameters |

All three work. Consistency matters more than the choice.

## A canonical structured system prompt

```markdown
# Role
You are a contract analyst.

# Task
Extract the payment terms from one contract.

# Steps
1. Find the payment clause.
2. Extract amount, currency, due-days, late-fee.
3. If a field is absent, use null. Never guess.

# Rules
- Currency must be a 3-letter ISO code.
- due_days is an integer number of days from invoice date.

# Output
JSON matching the PaymentTerms schema. No prose.
```

Notice: **role, task, steps, rules, output.** The "Steps" section is doing real
work — it is a lightweight chain-of-thought scaffold that keeps the model from
skipping to the answer.

## Why structure beats prose

- **Editable** — you can change one rule without rereading a paragraph.
- **Diffable** — code review of prompts becomes possible.
- **Composable** — you can assemble sections from parts (a shared safety block +
  a task block).
- **Attention-friendly** — the model can "look up" the rules section when
  generating.

## Numbered steps: the cheap accuracy win

For any multi-part task, giving explicit ordered steps reliably improves output.
It's not magic — you're removing the model's need to invent a plan.

## Gotchas

- Don't mix notations randomly (`# Rules` in one place, `<rules>` in another).
- Structure is not a substitute for specificity — `# Rules\n- Be good` is still
  useless.
- Very deep nesting (4+ levels) helps nobody.

## Try it yourself

Run the example: the same extraction task as prose vs. structured. Then remove the
`# Steps` block and see how often the model drops the late-fee field.
