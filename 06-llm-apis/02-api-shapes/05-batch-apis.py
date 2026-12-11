"""Batch APIs: build JSONL, submit, poll, join results by custom_id.

Run:  python 05-batch-apis.py            # submits and polls (can take minutes)
      python 05-batch-apis.py --dry-run  # just build and show the JSONL
Needs: OPENAI_API_KEY  (ANTHROPIC_API_KEY optional)
"""

import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

MODEL = "gpt-4.1-mini"
WORKDIR = Path(__file__).parent / "_batch_tmp"

# Pretend these came from a database. The id IS the join key.
ROWS = [
    {"id": "ticket-1001", "text": "I was charged twice this month"},
    {"id": "ticket-1002", "text": "The CSV export never finishes"},
    {"id": "ticket-1003", "text": "Can you add Okta SSO?"},
    {"id": "ticket-1004", "text": "Where do I download my invoice?"},
    {"id": "ticket-1005", "text": "Bulk import silently drops rows"},
]

SYSTEM = ("Classify the ticket as billing, bug, feature_request or howto. "
          "Reply with the single label only.")

SCHEMA = {
    "type": "object",
    "properties": {
        "label": {
            "type": "string",
            "enum": ["billing", "bug", "feature_request", "howto"],
        }
    },
    "required": ["label"],
    "additionalProperties": False,
}


def build_jsonl(path: Path) -> None:
    """One JSON object per line. custom_id is YOUR primary key."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in ROWS:
            request = {
                "custom_id": row["id"],  # <- join on this, never on order
                "method": "POST",
                "url": "/v1/responses",
                "body": {
                    "model": MODEL,
                    "instructions": SYSTEM,
                    "input": f"<ticket>{row['text']}</ticket>",
                    "temperature": 0,
                    "max_output_tokens": 60,
                    # structured output matters more in batch: you can't eyeball 50k rows
                    "text": {
                        "format": {
                            "type": "json_schema",
                            "name": "label",
                            "schema": SCHEMA,
                            "strict": True,
                        }
                    },
                },
            }
            f.write(json.dumps(request) + "\n")


def openai_batch(dry_run: bool) -> None:
    from openai import OpenAI

    input_path = WORKDIR / "requests.jsonl"
    build_jsonl(input_path)
    print(f"  built {input_path} ({len(ROWS)} requests)")
    print("  first line:", input_path.read_text(encoding="utf-8").splitlines()[0][:130], "...")

    if dry_run:
        print("  --dry-run: not submitting")
        return

    client = OpenAI(timeout=60.0)

    uploaded = client.files.create(file=input_path.open("rb"), purpose="batch")
    batch = client.batches.create(
        input_file_id=uploaded.id,
        endpoint="/v1/responses",
        completion_window="24h",
        metadata={"job": "ticket-backfill", "run": "demo"},
    )
    # CHECKPOINT THIS ID somewhere durable, right now.
    (WORKDIR / "batch_id.txt").write_text(batch.id, encoding="utf-8")
    print(f"  submitted batch {batch.id} (id checkpointed to disk)")

    # ---- poll with backoff -------------------------------------------------
    delay = 5
    while True:
        batch = client.batches.retrieve(batch.id)
        counts = batch.request_counts
        print(f"  status={batch.status:<12} "
              f"completed={counts.completed}/{counts.total} failed={counts.failed}")
        if batch.status in {"completed", "failed", "expired", "cancelled"}:
            break
        time.sleep(delay)
        delay = min(delay * 1.5, 60)

    if batch.status != "completed":
        print(f"  batch ended as {batch.status}")

    # ---- results: JSONL, ORDER NOT GUARANTEED ------------------------------
    results: dict[str, str] = {}
    if batch.output_file_id:
        content = client.files.content(batch.output_file_id).text
        for line in content.splitlines():
            item = json.loads(line)
            body = item["response"]["body"]
            text = body["output"][0]["content"][0]["text"]
            results[item["custom_id"]] = json.loads(text)["label"]

    errors: dict[str, str] = {}
    if batch.error_file_id:
        content = client.files.content(batch.error_file_id).text
        for line in content.splitlines():
            item = json.loads(line)
            errors[item["custom_id"]] = str(item.get("error"))

    print("\n  joined on custom_id:")
    for row in ROWS:
        label = results.get(row["id"])
        if label:
            print(f"    {row['id']}  {label:<16} {row['text'][:36]}")
        else:
            print(f"    {row['id']}  ERROR: {errors.get(row['id'], 'missing')[:60]}"
                  f"  -> resubmit just this one")


def anthropic_batch(dry_run: bool) -> None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("  (skipped - no ANTHROPIC_API_KEY)")
        return
    if dry_run:
        print("  --dry-run: not submitting")
        return

    from anthropic import Anthropic

    client = Anthropic()
    batch = client.messages.batches.create(
        requests=[
            {
                "custom_id": row["id"],
                "params": {
                    "model": "claude-haiku-4-5",
                    "max_tokens": 60,
                    "system": SYSTEM,
                    "messages": [{"role": "user", "content": row["text"]}],
                },
            }
            for row in ROWS
        ]
    )
    print(f"  submitted {batch.id} (no file upload needed)")

    delay = 5
    while True:
        batch = client.messages.batches.retrieve(batch.id)
        print(f"  processing_status={batch.processing_status} "
              f"counts={batch.request_counts}")
        if batch.processing_status == "ended":
            break
        time.sleep(delay)
        delay = min(delay * 1.5, 60)

    for result in client.messages.batches.results(batch.id):
        if result.result.type == "succeeded":
            text = result.result.message.content[0].text.strip()
            print(f"    {result.custom_id}  {text[:40]}")
        else:
            print(f"    {result.custom_id}  {result.result.type} -> retry lane")


def cost_comparison() -> None:
    """Illustrative: batch is roughly half price on tokens."""
    n = 50_000
    in_tok, out_tok = 350, 12
    price_in, price_out = 0.40, 1.60  # per 1M tokens - check current pricing
    realtime = n * (in_tok * price_in + out_tok * price_out) / 1_000_000
    print(f"  {n:,} classifications")
    print(f"    real time : ${realtime:,.2f}")
    print(f"    batch     : ${realtime * 0.5:,.2f}   (~50% off, no rate-limit fight)")
    print("    note: prompt caching generally does NOT apply inside batch")


def main() -> None:
    dry_run = "--dry-run" in sys.argv
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in .env first.")

    print("=" * 70 + "\n1. OPENAI BATCH")
    openai_batch(dry_run)
    print("=" * 70 + "\n2. ANTHROPIC BATCH")
    anthropic_batch(dry_run)
    print("=" * 70 + "\n3. COST")
    cost_comparison()


if __name__ == "__main__":
    main()
