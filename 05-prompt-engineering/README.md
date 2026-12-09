# 5. Prompt Engineering

Prompt engineering is the craft of writing the *input* to a language model so the
*output* is reliable enough to build software on. Not tricks — engineering:
structure, constraints, tests, versions.

## Learning order

### [01-foundations](01-foundations/)
| File | Subtopic |
|---|---|
| 01 | Prompt structure |
| 02 | System prompts |
| 03 | User prompts |
| 04 | Zero-shot prompting |
| 05 | Few-shot prompting |
| 06 | Role prompting |

### [02-templates-and-context](02-templates-and-context/)
| File | Subtopic |
|---|---|
| 01 | Prompt templates |
| 02 | Context injection |
| 03 | Instruction hierarchy |

### [03-structured-prompting](03-structured-prompting/)
| File | Subtopic |
|---|---|
| 01 | Structured prompting |
| 02 | XML / JSON prompting |
| 03 | Output constraints |
| 04 | Structured outputs |
| 05 | JSON Schema |
| 06 | Pydantic structured outputs |

### [04-composition](04-composition/)
| File | Subtopic |
|---|---|
| 01 | Prompt chaining |
| 02 | Prompt decomposition |
| 03 | Query rewriting |

### [05-lifecycle](05-lifecycle/)
| File | Subtopic |
|---|---|
| 01 | Prompt optimization |
| 02 | Prompt versioning |
| 03 | Prompt caching |

### [06-security](06-security/)
| File | Subtopic |
|---|---|
| 01 | Prompt injection |
| 02 | Indirect prompt injection |
| 03 | Jailbreaking |

### [07-long-context](07-long-context/)
| File | Subtopic |
|---|---|
| 01 | Context-window management |
| 02 | Long-context prompting |

## The 10-second summary

A good production prompt has six parts, in this order:

1. **Role** — who the model is acting as
2. **Task** — the single thing to do
3. **Context** — the data it may use (clearly delimited)
4. **Rules** — what it must and must not do
5. **Examples** — 1–5 input/output pairs
6. **Output format** — a schema, not a description

If output quality is bad, the fix is almost always *more specific rules* or
*better examples*, not fancier wording.

## Running the examples

Most files need one provider key in `.env`. Files marked **no API key needed**
just print prompts so you can see the shape of them.
