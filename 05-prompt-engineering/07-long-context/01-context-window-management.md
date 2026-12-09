# Context-Window Management

## What it is

The context window is the **total token budget** for one request: system prompt +
tools + history + retrieved docs + the model's own output. Managing it means
deciding, on every call, what earns a place in that budget.

```
window = input_tokens + max_output_tokens
```

Blowing the window is a hard API error. Filling it with junk is a silent quality
error, which is worse.

## Budget it explicitly

Give every section a cap, and enforce the caps in code:

| Section | Typical cap |
|---|---|
| System prompt + tools | fixed, known at build time |
| Retrieved context | 40–60% of remaining |
| Conversation history | 20–30% of remaining |
| Reserved for output | `max_output_tokens`, always reserved first |

Reserve output space **first**. Truncated JSON is the classic production bug.

## Counting tokens

- OpenAI: `tiktoken` locally, and `usage` on the response for the truth.
- Anthropic: `client.messages.count_tokens(...)`.
- Rough rule for English: `tokens ≈ chars / 4` ≈ `words × 1.3`. Fine for budgeting,
  not for hard limits. Code, JSON and non-Latin scripts are much denser.

## History strategies, cheapest first

1. **Sliding window** — keep the last N turns. Trivial, loses old facts.
2. **Sliding window + pinned facts** — keep last N turns plus a small "known facts"
   block you maintain (user's name, plan, the ticket id).
3. **Rolling summary** — when history exceeds a threshold, summarise the oldest
   half into a paragraph and drop it. Best quality/cost trade-off for chat.
4. **Retrieve-from-history** — store all turns in a vector store and retrieve only
   the relevant ones. Best for very long relationships; more machinery.

Always keep the **first** turn (it often contains the task) and the **last few**
turns verbatim.

## Trimming retrieved context

- Deduplicate near-identical chunks (they're common after overlapping splits).
- Drop chunks below a similarity threshold — an irrelevant chunk is worse than no
  chunk.
- Compress: run an extractive filter that keeps only sentences relevant to the query
  (see *context compression* in topic 9).

## Signals you're mismanaging it

- Cost per request creeping up while quality stays flat → you're padding.
- Model "forgets" instructions late in long chats → re-assert rules near the end.
- Answers get vaguer as the conversation grows → history is crowding out retrieval.
- Occasional truncated JSON → no output reservation.

## Gotchas

- Tool definitions count as input tokens on every call. 20 tools can be thousands
  of tokens; load tools dynamically if you have many.
- Reasoning models spend hidden tokens on thinking that also count toward output.
  Budget generously.
- Trimming history breaks prompt caching if you trim from the *front* of the
  cacheable prefix — trim history, keep the system prefix byte-identical.
- Images/audio consume large token equivalents. Count them.

## Try it yourself

Run the example: a budgeted context assembler with a rolling summary, showing token
counts per section and what got evicted at each turn.
