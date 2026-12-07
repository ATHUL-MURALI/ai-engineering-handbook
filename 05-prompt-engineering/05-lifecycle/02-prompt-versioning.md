# Prompt Versioning

## What it is

Treating prompts as **released artifacts**: each has an id, a version, a changelog,
an eval score, and a rollback path. Because a prompt change is a behaviour change
in production, and behaviour changes need the same discipline as code deploys.

## Why string literals in code aren't enough

- You can't answer "which prompt produced this bad output last Tuesday?"
- You can't roll back a wording change without a redeploy.
- You can't A/B two versions.
- You can't tell whether quality dropped because of the prompt or the model.

## The minimum viable setup

Store prompts as files, load them at startup, log the version with every call.

```
prompts/
  classify_ticket/
    v1.yaml
    v2.yaml
    v3.yaml      <- current
```

```yaml
id: classify_ticket
version: 3
model: gpt-4.1-mini
temperature: 0
created: 2026-08-20
changelog: "Added 5 examples covering the howto/bug boundary."
eval: { set: eval/tickets.jsonl, accuracy: 0.92 }
system: |
  Classify the support ticket...
user: |
  <ticket>$ticket</ticket>
```

Then log, on every request: `prompt_id`, `version`, `model`, `input_hash`,
`tokens`, `latency`, `outcome`. Now every production output is traceable to an
exact prompt.

## Version-pinning the model too

A prompt tuned on `gpt-4.1-mini-2025-04-14` is not guaranteed to behave the same on
next quarter's alias. Pin the dated model id in the prompt file. Upgrading the model
is then an explicit, eval-gated version bump — not a silent drift.

## Semantics of a bump

- **Patch** — typo, formatting. No eval re-run needed (but cheap to do anyway).
- **Minor** — new rule/example, same output schema. Re-run evals.
- **Major** — output schema changed. Downstream code must change too; deploy
  together.

## Rollout strategies

- **Shadow** — run v3 alongside v2, log both, serve v2. Zero risk, real data.
- **Canary** — 5% of traffic to v3, compare metrics, ramp.
- **Kill switch** — an env var or feature flag that pins the active version, so
  rollback is a config change, not a deploy.

## Tooling

LangSmith, Langfuse, PromptLayer and friends give you hosted prompt registries with
versions, diffs and eval links. Worth adopting once more than one person edits
prompts. Start with files in git — it is 90% of the value.

## Gotchas

- Don't version prompts *inside* the database rows they produced; you'll lose the
  history when someone edits.
- Log a **hash** of the rendered prompt, not the full text, if inputs contain PII —
  then you can still prove which prompt ran.
- Keep old versions loadable. Reproducing a six-month-old output requires the old
  prompt *and* the old model id.

## Try it yourself

Run the example: a file-backed registry with three versions, a canary router, and
per-call trace logging. Then bump the active version via the `ACTIVE_VERSION` env
var without touching code.
