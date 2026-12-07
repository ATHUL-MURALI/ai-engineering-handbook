# Prompt Caching

## What it is

Providers can cache the **KV state of a prompt prefix**. If your next request starts
with the exact same tokens, the model skips recomputing them: you pay a fraction of
the input price and get a faster first token.

Typical economics:

| | OpenAI | Anthropic |
|---|---|---|
| Cache write | same as normal input | ~1.25× input price |
| Cache read | ~10–50% of input price | ~0.1× input price |
| TTL | ~5–60 min, automatic | 5 min default, 1 h option |
| Trigger | automatic, ≥1024-token prefix | explicit `cache_control` markers |
| Granularity | prefix, in ~128-token blocks | up to 4 breakpoints |

Numbers move — check current provider docs. The *design implication* is stable.

## The one rule: stable stuff first

Caching is **prefix-based**. One changed token invalidates everything after it. So
order your prompt:

```
[ system rules        ]  <- never changes        \
[ tool definitions    ]  <- changes on deploy     |  CACHE THIS
[ big static context  ]  <- changes rarely       /
[ conversation history]  <- grows                 \
[ retrieved chunks    ]  <- per request            |  don't cache
[ user question       ]  <- per request           /
```

Common mistakes that destroy your hit rate:

- Putting a timestamp or request id at the top of the system prompt.
- Injecting the user's name/locale before the static rules.
- Reordering tool definitions between calls (sort them!).
- Regenerating a JSON schema with non-deterministic key order.

## Anthropic: explicit breakpoints

```python
system=[
    {"type": "text", "text": BIG_STATIC_RULES,
     "cache_control": {"type": "ephemeral"}},   # <- cache up to here
]
```

You mark where the cacheable prefix ends. For a long chat, put a breakpoint after
the last stable turn and move it forward as the conversation grows.

## OpenAI: automatic, but help it

No markers. Prefixes ≥1024 tokens are cached automatically. You help by keeping the
prefix identical and by passing a stable `prompt_cache_key` (or `user`) so requests
from the same session route to the same cache.

## When it pays off

- Long system prompts / many tool definitions (agents!) — huge win.
- Multi-turn chat over a fixed document — huge win.
- Batch classification with a big few-shot block — huge win.
- One-off short prompts — no effect.

Reading the usage fields tells you if it's working: OpenAI reports
`input_tokens_details.cached_tokens`; Anthropic reports
`cache_creation_input_tokens` / `cache_read_input_tokens`.

## Gotchas

- Cache hits are **not** guaranteed — treat them as an optimisation, never as
  correctness or state. The model still needs the tokens in the request.
- Caching does not reduce **context-window usage**. A 100k-token cached prefix still
  consumes 100k of the window.
- Output tokens are never cached.
- Don't cache secrets you wouldn't want retained for the TTL.
- Anthropic's minimum cacheable length varies by model (e.g. ~1024 or ~2048
  tokens); below it, markers do nothing.

## Try it yourself

Run the example: the same long static prefix sent twice, printing cached-token
counts for OpenAI and Anthropic, plus a deliberately cache-busting variant so you
can see the hit rate collapse.
