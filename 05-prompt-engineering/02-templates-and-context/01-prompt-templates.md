# Prompt Templates

## What it is

A prompt template is a prompt with **named holes** in it, plus a function that fills
the holes. It turns prompt text from a string literal scattered through your code
into a reusable, testable artifact.

```
"Summarise this {doc_type} for a {audience} in {n} bullets:\n\n{content}"
```

## Why you always end up wanting one

- The same prompt is used from three places → don't copy-paste it.
- You need to A/B two wordings → templates make them swappable.
- You need to see the exact final prompt in a log → render it once, log it.
- Escaping: user content containing `{` or `}` must not break your formatter.

## Three levels, pick by need

1. **`str.format` / f-strings** — fine for one-off scripts. Fragile with braces in
   data.
2. **`string.Template` (`$name`)** — safer, because JSON braces in your data don't
   collide with the placeholder syntax. Use `safe_substitute` to fail loudly only
   on real gaps.
3. **LangChain `ChatPromptTemplate`** — when you want typed input variables,
   partials, message lists, and composition with the rest of an LCEL chain (see
   topic 7).

## Rules that keep templates sane

- **Declare the variables.** A template that doesn't know its own inputs will be
  called wrong. A tiny dataclass or Pydantic model for the inputs is worth it.
- **Never interpolate untrusted data without a delimiter.** `{content}` should
  always sit inside `<content>...</content>`.
- **Keep the static parts static.** Put variables as late as possible so the
  unchanging prefix stays cacheable.
- **One template = one file (or one registry entry)**, not one line buried in a
  service class.

## Gotchas

- `"{...}".format()` on text containing `{"a": 1}` raises `KeyError`. Either escape
  `{{`/`}}` or use `string.Template`.
- Silent missing variables (`safe_substitute` everywhere) hide bugs — validate
  required keys explicitly.
- Don't build templates by concatenating conditionals until nobody can tell what
  the final prompt looks like. Render and print it in tests.

## Try it yourself

Run the example. It shows the fragile version failing on JSON-ish input, a robust
`string.Template` version, and a small typed registry. Then add a
`translate_to_language` template to the registry.
