"""Prompt versioning: a file-backed registry, canary routing, and trace logging.

The registry is written to disk on first run so you can see the layout.

Run:  python 02-prompt-versioning.py
Needs: OPENAI_API_KEY (optional -- without it, it prints the resolved prompt only)
"""

import hashlib
import json
import os
import random
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from string import Template

from dotenv import load_dotenv

load_dotenv()

PROMPT_DIR = Path(__file__).parent / "prompts" / "classify_ticket"

# --------------------------------------------------------------------------
# Prompt files. In a real repo these are hand-edited YAML/JSON in git.
# --------------------------------------------------------------------------
SEED_VERSIONS = {
    1: {
        "version": 1,
        "model": "gpt-4.1-mini-2025-04-14",  # pin the DATED id, not the alias
        "temperature": 0,
        "created": "2026-06-01",
        "changelog": "initial",
        "eval": {"set": "eval/tickets.jsonl", "accuracy": 0.75},
        "system": "Classify the support ticket. Reply with one label.",
        "user": "<ticket>$ticket</ticket>",
    },
    2: {
        "version": 2,
        "model": "gpt-4.1-mini-2025-04-14",
        "temperature": 0,
        "created": "2026-07-14",
        "changelog": "Added label definitions and an 'unknown' escape hatch.",
        "eval": {"set": "eval/tickets.jsonl", "accuracy": 0.83},
        "system": (
            "Classify the support ticket into exactly one label: "
            "billing, bug, feature_request, howto, unknown.\n"
            "Use 'unknown' when there is not enough information."
        ),
        "user": "<ticket>$ticket</ticket>",
    },
    3: {
        "version": 3,
        "model": "gpt-4.1-mini-2025-04-14",
        "temperature": 0,
        "created": "2026-08-20",
        "changelog": "Added 5 examples covering the howto/bug boundary.",
        "eval": {"set": "eval/tickets.jsonl", "accuracy": 0.92},
        "system": (
            "Classify the support ticket into exactly one label: "
            "billing, bug, feature_request, howto, unknown.\n"
            "Use 'unknown' when there is not enough information.\n\n"
            "Examples:\n"
            '"I can\'t find where to cancel" -> howto\n'
            '"The billing page returns a 500" -> bug\n'
            '"Charge appeared twice" -> billing\n'
            '"Please support SAML" -> feature_request\n'
            '"any update?" -> unknown'
        ),
        "user": "<ticket>$ticket</ticket>",
    },
}


def seed_registry() -> None:
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    for v, body in SEED_VERSIONS.items():
        path = PROMPT_DIR / f"v{v}.json"
        if not path.exists():
            path.write_text(json.dumps(body, indent=2), encoding="utf-8")


@dataclass(frozen=True, slots=True)
class VersionedPrompt:
    id: str
    version: int
    model: str
    temperature: float
    system: str
    user: Template
    changelog: str
    eval_score: float

    def render(self, **vars: object) -> tuple[str, str]:
        return self.system, self.user.substitute(**vars)


@dataclass
class Registry:
    prompt_id: str
    dir: Path
    versions: dict[int, VersionedPrompt] = field(default_factory=dict)

    def load(self) -> "Registry":
        for path in sorted(self.dir.glob("v*.json")):
            body = json.loads(path.read_text(encoding="utf-8"))
            self.versions[body["version"]] = VersionedPrompt(
                id=self.prompt_id,
                version=body["version"],
                model=body["model"],
                temperature=body["temperature"],
                system=body["system"],
                user=Template(body["user"]),
                changelog=body["changelog"],
                eval_score=body["eval"]["accuracy"],
            )
        return self

    def get(self, version: int | None = None) -> VersionedPrompt:
        if version is None:
            version = int(os.getenv("ACTIVE_VERSION", max(self.versions)))
        return self.versions[version]

    def canary(self, pct: float, candidate: int) -> VersionedPrompt:
        """Route `pct` of traffic to a candidate version."""
        return self.get(candidate if random.random() < pct else None)


def trace(prompt: VersionedPrompt, rendered_user: str, latency_s: float, output: str) -> None:
    """Log enough to reproduce, without logging PII."""
    record = {
        "ts": time.time(),
        "prompt_id": prompt.id,
        "prompt_version": prompt.version,
        "model": prompt.model,
        "temperature": prompt.temperature,
        # hash, not the text: reproducible without storing customer data
        "input_sha256": hashlib.sha256(rendered_user.encode()).hexdigest()[:16],
        "latency_ms": round(latency_s * 1000),
        "output": output,
    }
    print("TRACE " + json.dumps(record))


def main() -> None:
    seed_registry()
    reg = Registry("classify_ticket", PROMPT_DIR).load()

    print("Registry at:", PROMPT_DIR)
    for v, p in sorted(reg.versions.items()):
        marker = " <- active" if v == reg.get().version else ""
        print(f"  v{v}  acc={p.eval_score:.2f}  {p.changelog}{marker}")

    active = reg.get()
    system, user = active.render(ticket="The billing page returns a 500 error")
    print("\nRESOLVED PROMPT (v%d)\n[system] %s\n[user] %s" % (active.version, system, user))

    if not os.getenv("OPENAI_API_KEY"):
        print("\n(no OPENAI_API_KEY - stopping before the API call)")
        return

    from openai import OpenAI

    client = OpenAI()

    print("\n--- canary: 30% of traffic to v3, rest to v2 ---")
    random.seed(7)
    for _ in range(6):
        p = reg.canary(pct=0.30, candidate=3) if 3 in reg.versions else reg.get()
        p = p if p.version == 3 else reg.get(2)
        system, user = p.render(ticket="I can't find how to change my plan")
        t0 = time.perf_counter()
        out = client.responses.create(
            model=p.model, instructions=system, input=user, temperature=p.temperature
        ).output_text.strip()
        trace(p, user, time.perf_counter() - t0, out)

    print("\nRollback = set ACTIVE_VERSION=2 in the environment. No deploy needed.")
    print(f"Reproducing an old output = load v1 + its pinned model "
          f"({reg.get(1).model}).")


if __name__ == "__main__":
    main()
