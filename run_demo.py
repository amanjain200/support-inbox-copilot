"""Run a deterministic, no-API pass over the supplied sample inbox."""

import json
from pathlib import Path

from support_agent import process_all


DATA_PATH = Path(__file__).resolve().parent / "client-inbox.json"
OUTPUT_PATH = Path(__file__).resolve().parent / "deterministic_demo.txt"


def clean_subject(value: str) -> str:
    # Replace the fixture's en dash for terminals with limited Unicode support.
    return value.replace("–", "-")


def main() -> None:
    dataset = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    results = process_all(dataset)
    status_count = sum(row["auto_reply_candidate"] for row in results)
    ack_count = sum(row["auto_ack_candidate"] for row in results)
    review_count = sum(row["decision"] == "human_review" for row in results)

    # Opening with "w" replaces the prior run's output.
    with OUTPUT_PATH.open("w", encoding="utf-8") as output_file:
        def write(line: str = "") -> None:
            print(line)
            output_file.write(line + "\n")

        write("DETERMINISTIC INBOX DRAFT REPORT")
        write(f"Messages processed: {len(results)} | Messages sent: 0 | No API calls made")
        write("Status replies use exact ticket matches. Review all drafts before sending.")
        write()
        for row in results:
            if row["auto_reply_candidate"]:
                handling = "Status draft - review before use"
            elif row["auto_ack_candidate"]:
                handling = "Acknowledgement candidate - not sent"
            else:
                handling = f"Human review - {row['category'].replace('_', ' ')}"

            write("=" * 72)
            write(f"{row['id']} | {clean_subject(row['subject'])}")
            write(f"Handling: {handling}")
            lookup = row["ticket_lookup"]
            if lookup.get("found"):
                ticket = lookup["ticket"]
                record = f"{ticket['ticket']} -> {ticket['status']} (exact match)"
                if ticket.get("product"):
                    record += f" | {ticket['product']}"
                if ticket.get("visit_date"):
                    record += f" | visit {ticket['visit_date']} {ticket.get('slot') or ''}".rstrip()
                write(f"Ticket data: {record}")
            elif row.get("ticket_id"):
                write(f"Ticket data: {row['ticket_id']} -> no exact match")
            else:
                write("Ticket data: no service request number found")
            write("Reply draft:")
            for line in row["reply_draft"].splitlines():
                write(f"  {line}")
            write()

        write("SUMMARY")
        write(f"Status drafts (review before use): {status_count}")
        write(f"Acknowledgement candidates: {ack_count}")
        write(f"Messages requiring human review: {review_count}")
        write("Messages sent: 0")

    print(f"\nSaved (replaced previous run): {OUTPUT_PATH.name}")


if __name__ == "__main__":
    main()
