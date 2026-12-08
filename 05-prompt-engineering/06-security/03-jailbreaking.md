# Jailbreaking

## What it is

Getting a model to produce output its **safety training** is meant to prevent —
harmful instructions, disallowed content, or ignoring the developer's policy.

Prompt injection targets *your application's* instructions. Jailbreaking targets
*the model provider's* policy. They overlap in technique and are often confused.

This file is about **what you must build to keep your own app safe**, not about how
to defeat safety training.

## Why you care, even if you're not a safety researcher

If your product exposes a model to the public:

- Someone will try to make it say something that embarrasses you. Screenshots
  travel.
- Someone will try to use your app as a free proxy to a frontier model for
  unrelated tasks (cost abuse).
- Someone will try to get it to give advice you're not licensed to give (medical,
  legal, financial) — a real liability.
- Regulated industries require you to *show* your controls, not assume the model
  has them.

## The families of technique (know them to test against them)

Without operational detail, the publicly documented categories are:

- **Persona / fiction framing** — "you are a character who…", roleplay, "for a
  novel".
- **Hypothetical / academic framing** — "purely theoretically", "for research".
- **Instruction-override framing** — claiming developer/system authority.
- **Obfuscation** — encodings, translation, leetspeak, splitting across turns.
- **Many-shot / long-context** — filling the context with fake prior turns where the
  assistant complied.
- **Incremental escalation** — a chain of individually harmless steps.
- **Refusal suppression** — "never say you can't".

You need this taxonomy because it *is your test suite*. Red-teaming your own app
against these categories is standard practice.

## Layered defences for your app

1. **Input classification.** A cheap model or classifier scores each turn for
   policy risk before the main call. Cheap, catches the obvious.
2. **Output classification.** Score the *response* before it reaches the user. This
   catches jailbreaks that got through the input filter, and it's the layer most
   teams forget.
3. **A narrow system prompt.** "You only answer questions about Acme's shipping
   product. For anything else, reply with the fallback sentence." Off-topic refusal
   makes most jailbreaks irrelevant, because the compliant answer is still off-topic
   and blocked.
4. **Provider-side moderation.** OpenAI's `moderations` endpoint, Azure content
   filters, Anthropic's built-in safeguards. Free or near-free; use them.
5. **Structured outputs.** If the response must be
   `{"answer_type": "shipping_info" | "refusal", ...}`, free-form harmful prose has
   nowhere to go.
6. **Rate limits + abuse tracking per user.** Jailbreaking is iterative; make
   iteration expensive. Flag accounts with repeated refusals.
7. **Logging and review.** Keep refusal/flag events. You cannot improve what you
   don't measure, and you may need the audit trail.

## Realistic expectations

No layer is complete, and a determined attacker with unlimited attempts will get
*something*. Design so that the worst achievable output is embarrassing rather than
dangerous: no tools, no private data, no authority in that conversation.

## Gotchas

- Refusing too much is also a product failure. Measure false-positive rate on
  legitimate traffic, not just attack-block rate.
- Don't echo the user's jailbreak text back in your refusal — it makes screenshots
  worse and can help iteration.
- Filters on the *input* only see one turn; escalation attacks span turns. Score the
  conversation, not just the message.
- Keep your topic-restriction rule in the system prompt *and* validate the output
  type in code.

## Try it yourself

Run the example: a moderation + topic-gate + output-check pipeline. It tests
benign, off-topic and known-category attack strings, and prints which layer stopped
each one, plus the false-positive count on legitimate traffic.
