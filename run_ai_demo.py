"""Run the review-first demo with a DeepSeek agent and exact ticket lookup tool."""

import argparse
import json
import os
from pathlib import Path

from support_agent import deepseek_agent_draft, process_all


DATA_PATH = Path(__file__).resolve().parent / "client-inbox.json"
OUTPUT_PATH = Path(__file__).resolve().parent / "ai_demo.txt"
UNVERIFIED_FOLLOW_UP_PHRASES = (
    "as soon as",
    "we will update",
    "we'll update",
    "we will call",
    "we'll call",
    "we will let you know",
    "we'll let you know",
    "jaise hi",
    "aapko bataya jayega",
)


def clean_subject(value: str) -> str:
    return value.replace("\u2013", "-")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--api-key-env",
        default="DEEPSEEK_API_KEY",
        help="name of the environment variable holding the DeepSeek key (default: DEEPSEEK_API_KEY)",
    )
    parser.add_argument("--model", default=os.environ.get("DEEPSEEK_MODEL", "deepseek-flash"))
    args = parser.parse_args()

    api_key = os.environ.get(args.api_key_env, "").strip()
    api_failed = False
    # Replace the previous report so this file always matches the latest run.
    with OUTPUT_PATH.open("w", encoding="utf-8") as output_file:
        def write(line: str = "") -> None:
            print(line)
            output_file.write(line + "\n")

        if not api_key:
            write(f"AI demo not run: set {args.api_key_env} to your DeepSeek API key.")
            write(f"Then run: py run_ai_demo.py --api-key-env {args.api_key_env}")
            write(f"Output file: {OUTPUT_PATH.name}")
            return 2

        os.environ["DEEPSEEK_API_KEY"] = api_key
        os.environ["DEEPSEEK_MODEL"] = args.model
        dataset = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        results = process_all(dataset)
        write(f"AI inbox draft report | model: {args.model}")
        write(f"Processed {len(results)} messages. Nothing is sent automatically.")
        write("AI drafts need human approval. Check any future-update promise; the ticket export has no follow-up policy.")
        write()

        ai_available = True
        ai_drafts = 0
        deterministic_replies = 0
        for row in results:
            lookups = []
            if row["ai_eligible"] and ai_available:
                try:
                    outcome = deepseek_agent_draft(row, dataset["open_tickets_export"])
                    reply = outcome["reply_draft"]
                    lookups = outcome["tool_lookups"]
                    if outcome["reply_source"] == "model_with_ticket_lookup":
                        ai_drafts += 1
                        handling = "AI draft - human approval required"
                    else:
                        deterministic_replies += 1
                        handling = "Human review - no exact ticket match; deterministic ask/verify reply"
                except RuntimeError as error:
                    write(f"DeepSeek request failed; using deterministic drafts for remaining messages ({error}).")
                    reply = row["reply_draft"]
                    handling = "Human review - deterministic fallback" if row["decision"] == "human_review" else "Deterministic status draft - approval required"
                    ai_available = False
                    api_failed = True
                    deterministic_replies += 1
            elif row["ai_eligible"]:
                reply = row["reply_draft"]
                handling = "Human review - deterministic fallback" if row["decision"] == "human_review" else "Deterministic status draft - approval required"
                deterministic_replies += 1
            elif row["auto_ack_candidate"]:
                reply = row["reply_draft"]
                handling = "Acknowledgement candidate - not sent"
            else:
                reply = row["reply_draft"]
                handling = f"Human review - {row['category'].replace('_', ' ')}"

            write("-" * 72)
            write(f"{row['id']} | {clean_subject(row['subject'])}")
            write(f"Handling: {handling}")
            for result in lookups:
                if result.get("found"):
                    ticket = result["ticket"]
                    write(f"Ticket lookup: {ticket['ticket']} -> {ticket['status']} (exact match)")
                else:
                    write(f"Ticket lookup: {result.get('requested_id', '')} -> no exact match")
            if not lookups and row["ticket_lookup"].get("found"):
                ticket = row["ticket_lookup"]["ticket"]
                write(f"Local ticket record: {ticket['ticket']} -> {ticket['status']} (exact match)")
            write("Reply draft:")
            for line in reply.splitlines():
                write(f"  {line}")
            reply_lower = reply.casefold()
            if handling.startswith("AI draft") and any(phrase in reply_lower for phrase in UNVERIFIED_FOLLOW_UP_PHRASES):
                write("Review flag: this draft promises a future update not shown in the ticket data.")
            write()

        other_human_review = sum(row["decision"] == "human_review" and not row["ai_eligible"] for row in results)
        acknowledgements = sum(row["auto_ack_candidate"] for row in results)
        write()
        write("Summary")
        write(f"Messages processed: {len(results)}")
        write(f"AI-generated drafts (human approval required): {ai_drafts}")
        write(f"Deterministic fallbacks for AI-eligible messages: {deterministic_replies} (no-match rows require human review)")
        write(f"Other messages requiring human review: {other_human_review}")
        write(f"Acknowledgement candidates: {acknowledgements}")
        write("Messages sent: 0")

    print(f"\nSaved (replaced previous run): {OUTPUT_PATH.name}")
    return 1 if api_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
