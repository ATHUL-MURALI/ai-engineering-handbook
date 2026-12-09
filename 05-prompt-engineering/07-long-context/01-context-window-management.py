"""Context-window management: a budgeted assembler with rolling summarisation.

Run:  python 01-context-window-management.py
Needs: OPENAI_API_KEY (optional -- runs offline with an estimator if absent)
"""

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()

MODEL = "gpt-4.1-mini"
CONTEXT_WINDOW = 8_000  # artificially small so the eviction logic actually fires
RESERVE_FOR_OUTPUT = 1_000

SYSTEM_PROMPT = (
    "You are Acme's support assistant. Be concise, cite doc ids, never guess. "
    "Follow the escalation policy and the refund policy at all times."
)


# --------------------------------------------------------------------------
# Token counting: exact with tiktoken, estimated otherwise.
# --------------------------------------------------------------------------
try:
    import tiktoken

    _enc = tiktoken.get_encoding("o200k_base")

    def count_tokens(text: str) -> int:
        return len(_enc.encode(text))

    COUNTER = "tiktoken"
except Exception:  # tiktoken not installed
    def count_tokens(text: str) -> int:
        return max(1, len(text) // 4)  # rough English rule

    COUNTER = "estimate (chars/4)"


@dataclass
class Turn:
    role: str
    content: str

    @property
    def tokens(self) -> int:
        return count_tokens(self.content) + 4  # per-message overhead


@dataclass
class Conversation:
    """Sliding window + pinned facts + rolling summary."""

    system: str
    pinned_facts: dict[str, str] = field(default_factory=dict)
    summary: str = ""
    turns: list[Turn] = field(default_factory=list)
    keep_recent: int = 4

    # ---- budget ---------------------------------------------------------
    @property
    def budget(self) -> int:
        return CONTEXT_WINDOW - RESERVE_FOR_OUTPUT  # reserve OUTPUT FIRST

    def fixed_tokens(self) -> int:
        facts = self.render_facts()
        return count_tokens(self.system) + count_tokens(facts) + count_tokens(self.summary)

    def render_facts(self) -> str:
        if not self.pinned_facts:
            return ""
        body = ", ".join(f"{k}={v}" for k, v in self.pinned_facts.items())
        return f"<known_facts>{body}</known_facts>"

    # ---- assembly -------------------------------------------------------
    def assemble(self, retrieved: list[str], question: str) -> tuple[list[dict], dict]:
        """Fill the budget: fixed -> question -> retrieval (capped) -> history."""
        used = self.fixed_tokens() + count_tokens(question)
        report = {"system+facts+summary": used - count_tokens(question),
                  "question": count_tokens(question)}

        # retrieval gets at most 50% of what's left
        retrieval_cap = int((self.budget - used) * 0.5)
        kept_docs: list[str] = []
        doc_tokens = 0
        for doc in retrieved:
            t = count_tokens(doc)
            if doc_tokens + t > retrieval_cap:
                break
            kept_docs.append(doc)
            doc_tokens += t
        used += doc_tokens
        report["retrieved"] = doc_tokens
        report["docs_dropped"] = len(retrieved) - len(kept_docs)

        # history takes whatever remains, newest first
        kept_turns: list[Turn] = []
        hist_tokens = 0
        for turn in reversed(self.turns):
            if used + hist_tokens + turn.tokens > self.budget:
                break
            kept_turns.append(turn)
            hist_tokens += turn.tokens
        kept_turns.reverse()
        report["history"] = hist_tokens
        report["turns_dropped"] = len(self.turns) - len(kept_turns)
        report["total_input"] = used + hist_tokens
        report["reserved_output"] = RESERVE_FOR_OUTPUT

        system_block = self.system
        if self.summary:
            system_block += f"\n\n<conversation_summary>{self.summary}</conversation_summary>"
        if facts := self.render_facts():
            system_block += f"\n\n{facts}"

        docs_block = "\n".join(f"<doc id='{i}'>{d}</doc>" for i, d in enumerate(kept_docs, 1))
        messages = [{"role": "system", "content": system_block}]
        messages += [{"role": t.role, "content": t.content} for t in kept_turns]
        messages.append(
            {"role": "user", "content": f"<context>\n{docs_block}\n</context>\n\n{question}"}
        )
        return messages, report

    # ---- rolling summary -------------------------------------------------
    def maybe_summarise(self, client=None) -> str | None:
        """When history is long, fold the oldest half into a summary paragraph."""
        history_tokens = sum(t.tokens for t in self.turns)
        if len(self.turns) <= self.keep_recent * 2 or history_tokens < 1200:
            return None

        cut = len(self.turns) - self.keep_recent
        old, self.turns = self.turns[:cut], self.turns[cut:]
        transcript = "\n".join(f"{t.role}: {t.content}" for t in old)

        if client is None:
            new = f"(offline) {len(old)} earlier turns covered: " + transcript[:180]
        else:
            new = client.responses.create(
                model=MODEL,
                instructions=(
                    "Update the running summary of a support conversation. "
                    "Keep every decision, id, number and commitment. Max 100 words. "
                    "Drop pleasantries."
                ),
                input=f"<existing_summary>{self.summary}</existing_summary>\n"
                      f"<new_turns>\n{transcript}\n</new_turns>",
                temperature=0,
            ).output_text.strip()

        self.summary = new
        return f"folded {len(old)} turns into the summary"


# --------------------------------------------------------------------------
FAKE_DOCS = [
    "Refunds: annual plans refundable pro-rata within 30 days of renewal. " * 8,
    "Escalation: enterprise tickets open >7 days go to tier 2 automatically. " * 8,
    "Shipping: EU deliveries take 2-4 business days. " * 8,
    "Unrelated: office closure dates for 2026. " * 8,
]

SCRIPT = [
    "Hi, I'm on the enterprise plan and my renewal charged twice.",
    "Order id is ORD-77120, charged on the 3rd.",
    "Can I get a refund for the duplicate?",
    "How long does that take?",
    "Also our import job has been failing since Tuesday.",
    "Ticket for that is T-4412, opened 9 days ago.",
    "Has it been escalated?",
    "What's the status now?",
]


def main() -> None:
    client = None
    if os.getenv("OPENAI_API_KEY"):
        from openai import OpenAI

        client = OpenAI()

    convo = Conversation(
        system=SYSTEM_PROMPT,
        pinned_facts={"plan": "enterprise", "order": "ORD-77120", "ticket": "T-4412"},
    )

    print(f"token counter: {COUNTER}")
    print(f"window={CONTEXT_WINDOW}, reserved output={RESERVE_FOR_OUTPUT}\n")

    for i, user_msg in enumerate(SCRIPT, 1):
        convo.turns.append(Turn("user", user_msg))
        if note := convo.maybe_summarise(client):
            print(f"  [{i}] {note}")

        messages, report = convo.assemble(FAKE_DOCS, user_msg)
        print(f"  turn {i}: input={report['total_input']:>5} "
              f"(fixed={report['system+facts+summary']}, "
              f"docs={report['retrieved']}, hist={report['history']})  "
              f"dropped: {report['docs_dropped']} docs / {report['turns_dropped']} turns")

        if client:
            out = client.responses.create(
                model=MODEL,
                input=messages,
                max_output_tokens=RESERVE_FOR_OUTPUT,
                temperature=0.2,
            )
            reply = out.output_text.strip()
            convo.turns.append(Turn("assistant", reply))
            print(f"          actual input tokens reported: {out.usage.input_tokens}")
        else:
            convo.turns.append(Turn("assistant", "(offline reply placeholder) " * 20))

    print("\nrolling summary now:\n ", convo.summary[:300] or "(none yet)")


if __name__ == "__main__":
    main()
