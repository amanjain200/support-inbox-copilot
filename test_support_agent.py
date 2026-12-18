import json
from pathlib import Path
import unittest
from unittest.mock import patch

from support_agent import (
    deepseek_agent_draft,
    confidently_extracted_ticket_id,
    extract_ticket_id,
    lookup_ticket,
    process_all,
    process_message,
    ticket_ids_in_message,
)


ROOT = Path(__file__).resolve().parent


class SupportAgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = json.loads((ROOT / "client-inbox.json").read_text(encoding="utf-8"))
        cls.export = cls.dataset["open_tickets_export"]

    def test_exact_ticket_lookup_and_complete_sample_coverage(self):
        self.assertTrue(lookup_ticket("SR 40112", self.export)["found"])
        self.assertFalse(lookup_ticket("SR-4011", self.export)["found"])
        results = process_all(self.dataset)
        self.assertEqual(len(results), 24)
        self.assertEqual({row["id"] for row in results}, {row["id"] for row in self.dataset["inbox"]})
        awaiting_part = next(row for row in results if row["id"] == "m10")
        self.assertIn("waiting for a part", awaiting_part["reply_draft"])
        self.assertNotIn("scheduled for", awaiting_part["reply_draft"])

    def test_sensitive_or_safety_messages_require_human_review(self):
        results = {row["id"]: row for row in process_all(self.dataset)}
        aadhaar_message = results["m08"]
        safety_message = results["m11"]
        self.assertEqual(aadhaar_message["decision"], "human_review")
        self.assertNotIn("4521 8890 1234", aadhaar_message["reply_draft"])
        self.assertEqual(safety_message["decision"], "human_review")
        self.assertFalse(aadhaar_message["auto_reply_candidate"])
        self.assertFalse(safety_message["auto_reply_candidate"])
        self.assertTrue(results["m23"]["auto_ack_candidate"])
        self.assertFalse(results["m23"]["auto_reply_candidate"])
        self.assertFalse(results["m16"]["auto_ack_candidate"])
        for row in results.values():
            self.assertNotRegex(row["reply_draft"], r"\bI've (?:sent|routed|flagged)\b")
        for message_id in ("m01", "m07", "m15"):
            self.assertEqual(results[message_id]["decision"], "human_review")
        self.assertEqual(results["m03"]["category"], "service_escalation")
        document_status_message = {
            "id": "synthetic-test",
            "subject": "Warranty claim status",
            "body": "Can you tell me whether my documents are complete? SR-40141",
        }
        waiting_docs = process_message(document_status_message, self.export)
        self.assertEqual(waiting_docs["decision"], "human_review")
        self.assertFalse(waiting_docs["auto_reply_candidate"])

    def test_missing_service_id_and_refund_requests_get_intent_specific_replies(self):
        status_without_id = process_message(
            {"id": "missing-id", "subject": "Service request status", "body": "Can you tell me when it is scheduled?"},
            self.export,
        )
        self.assertEqual(status_without_id["category"], "missing_ticket_id")
        self.assertIn("service request number", status_without_id["reply_draft"].lower())

        results = {row["id"]: row for row in process_all(self.dataset)}
        for message_id, order_id in (("m02", "KH-77821"), ("m18", "KH-77960")):
            refund = results[message_id]
            self.assertEqual(refund["decision"], "human_review")
            self.assertIn(order_id, refund["reply_draft"])
            self.assertIn("can't confirm", refund["reply_draft"])
            self.assertNotIn("service request number", refund["reply_draft"].lower())

    def test_ticket_extraction_only_passes_one_unique_literal_id(self):
        one = {"subject": "Status", "body": "Please check SR-40112"}
        several = {"subject": "Status", "body": "Please compare SR-40112 with SR-40087"}
        short = {"subject": "Status", "body": "Please check SR-4011"}
        self.assertEqual(extract_ticket_id(one), "SR-40112")
        self.assertEqual(confidently_extracted_ticket_id(one), "SR-40112")
        self.assertEqual(extract_ticket_id(several), "")
        self.assertEqual(confidently_extracted_ticket_id(several), "")
        self.assertEqual(extract_ticket_id(short), "SR-4011")
        self.assertEqual(confidently_extracted_ticket_id(short), "")
        self.assertEqual(ticket_ids_in_message(several), ["SR-40112", "SR-40087"])
        ambiguous = process_message(several, self.export)
        self.assertEqual(ambiguous["category"], "ambiguous_ticket_id")
        self.assertTrue(ambiguous["ai_eligible"])

    def test_ai_agent_has_one_shot_and_executes_exact_lookup_tool(self):
        message = next(row for row in self.dataset["inbox"] if row["id"] == "m05")
        tool_response = {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": "live_lookup_1",
                        "type": "function",
                        "function": {"name": "lookup_ticket", "arguments": '{"ticket_id":"SR-40087","evidence":"SR-40087"}'},
                    }],
                }
            }]
        }
        final_response = {"choices": [{"message": {"role": "assistant", "content": "Status draft."}}]}
        with patch("support_agent._deepseek_request", side_effect=[tool_response, final_response]) as request:
            outcome = deepseek_agent_draft(message, self.export)

        self.assertEqual(outcome["reply_source"], "model_with_ticket_lookup")
        self.assertEqual(outcome["tool_lookups"][0]["ticket"]["ticket"], "SR-40087")
        first_payload = request.call_args_list[0].args[0]
        actual_email = first_payload["messages"][-1]["content"]
        self.assertIn('"deterministic_ticket_id": "SR-40087"', actual_email)
        example_calls = [m for m in first_payload["messages"] if m.get("role") == "assistant" and m.get("tool_calls")]
        self.assertEqual(example_calls[0]["tool_calls"][0]["id"], "example_lookup_1")
        final_messages = request.call_args_list[1].args[0]["messages"]
        self.assertTrue(any(m.get("role") == "tool" and "Split AC" in m.get("content", "") for m in final_messages))

    def test_ai_extracts_candidates_when_regex_cannot_choose_one(self):
        message = {
            "id": "ambiguous-test",
            "subject": "Which repair is scheduled?",
            "body": "Please compare SR-40112 and SR-40087 for me.",
        }
        first_response = {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {"id": "lookup_a", "type": "function", "function": {"name": "lookup_ticket", "arguments": '{"ticket_id":"SR-40112","evidence":"SR-40112"}'}},
                        {"id": "lookup_b", "type": "function", "function": {"name": "lookup_ticket", "arguments": '{"ticket_id":"SR-40087","evidence":"SR-40087"}'}},
                    ],
                }
            }]
        }
        final_response = {"choices": [{"message": {"role": "assistant", "content": "I found two tickets. Which one would you like me to check?"}}]}
        with patch("support_agent._deepseek_request", side_effect=[first_response, final_response]) as request:
            outcome = deepseek_agent_draft(message, self.export)

        self.assertEqual(outcome["reply_source"], "model_with_ticket_lookup")
        self.assertEqual(len([item for item in outcome["tool_lookups"] if item.get("found")]), 2)
        first_payload = request.call_args_list[0].args[0]
        self.assertEqual(first_payload["tool_choice"], "auto")
        actual_email = json.loads(first_payload["messages"][-1]["content"])
        self.assertNotIn("deterministic_ticket_id", actual_email)
        self.assertIn("SR-40112 and SR-40087", actual_email["body"])

    def test_ai_can_extract_a_ticket_from_ticket_context_when_regex_has_no_match(self):
        message = {
            "id": "nonstandard-ticket-test",
            "subject": "Service repair status",
            "body": "Could you check ticket number 40087?",
        }
        tool_response = {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": "context_lookup",
                        "type": "function",
                        "function": {"name": "lookup_ticket", "arguments": '{"ticket_id":"SR-40087","evidence":"ticket number 40087"}'},
                    }],
                }
            }]
        }
        final_response = {"choices": [{"message": {"role": "assistant", "content": "The ticket is scheduled."}}]}
        with patch("support_agent._deepseek_request", side_effect=[tool_response, final_response]):
            outcome = deepseek_agent_draft(message, self.export)
        self.assertEqual(outcome["reply_source"], "model_with_ticket_lookup")
        self.assertEqual(outcome["tool_lookups"][0]["ticket"]["ticket"], "SR-40087")

    def test_ai_cannot_use_a_ticket_number_absent_from_the_email(self):
        message = {"subject": "Service status", "body": "Please check SR-40087."}
        tool_response = {"choices": [{"message": {
            "role": "assistant", "content": None,
            "tool_calls": [{
                "id": "wrong_ticket", "type": "function",
                "function": {
                    "name": "lookup_ticket",
                    "arguments": json.dumps({"ticket_id": "SR-40112", "evidence": "SR-40112"}),
                },
            }],
        }}]}
        final_response = {"choices": [{"message": {"content": "An unsupported answer."}}]}
        with patch("support_agent._deepseek_request", side_effect=[tool_response, final_response]):
            outcome = deepseek_agent_draft(message, self.export)
        self.assertFalse(outcome["tool_lookups"][0]["found"])
        self.assertEqual(outcome["reply_source"], "deterministic_fallback")
        self.assertNotIn("unsupported answer", outcome["reply_draft"])
        self.assertIn("SR-40087", outcome["reply_draft"])

    def test_short_ticket_id_is_left_for_ai_to_check_without_guessing(self):
        message = next(row for row in self.dataset["inbox"] if row["id"] == "m14")
        tool_response = {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": "short_id_lookup",
                        "type": "function",
                        "function": {"name": "lookup_ticket", "arguments": '{"ticket_id":"SR-4011","evidence":"SR-4011"}'},
                    }],
                }
            }]
        }
        final_response = {"choices": [{"message": {"role": "assistant", "content": "I could not find that ticket."}}]}
        with patch("support_agent._deepseek_request", side_effect=[tool_response, final_response]) as request:
            outcome = deepseek_agent_draft(message, self.export)
        self.assertEqual(outcome["reply_source"], "deterministic_fallback")
        self.assertFalse(outcome["tool_lookups"][0]["found"])
        payload = request.call_args_list[0].args[0]
        self.assertEqual(payload["tool_choice"], "auto")
        actual_email = json.loads(payload["messages"][-1]["content"])
        self.assertNotIn("deterministic_ticket_id", actual_email)


if __name__ == "__main__":
    unittest.main()
