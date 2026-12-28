"""Offline tests for selective dialogue routing; never call the live Groq API."""

import unittest
from unittest.mock import patch

from agent.dialogue_engine import (
    _should_call_groq,
    generate_dialogue_response,
)


class DialogueRoutingTests(unittest.TestCase):
    def test_greeting_skips_groq(self):
        self.assertFalse(_should_call_groq("hello", {"message_type": "greeting"}))

    def test_simple_food_request_skips_groq(self):
        self.assertFalse(_should_call_groq(
            "chicken biryani",
            {"message_type": "food_request", "conversation_action": "new_request"},
        ))

    def test_ambiguous_craving_uses_groq(self):
        self.assertTrue(_should_call_groq(
            "something nice",
            {"message_type": "food_request", "conversation_action": "new_request"},
        ))

    def test_contextual_refinement_uses_groq(self):
        self.assertTrue(_should_call_groq(
            "make it spicier",
            {"message_type": "food_request", "conversation_action": "refinement"},
        ))

    def test_general_conversation_uses_groq(self):
        self.assertTrue(_should_call_groq("I'm having a bad day", {"message_type": "general"}))

    @patch("agent.dialogue_engine._groq_reply", return_value="A natural reply")
    def test_groq_reply_is_used_when_routed(self, groq_reply):
        answer = generate_dialogue_response(
            "something nice", [], {"message_type": "food_request"}, []
        )
        self.assertEqual(answer, "A natural reply")
        groq_reply.assert_called_once()

    @patch("agent.dialogue_engine._groq_reply", side_effect=RuntimeError("unexpected"))
    def test_unexpected_groq_error_falls_back_without_retry(self, groq_reply):
        answer = generate_dialogue_response(
            "I'm having a bad day", [], {"message_type": "general"}, []
        )
        self.assertEqual(answer, "I'm here 😊 What's on your mind?")
        groq_reply.assert_called_once()

    def test_local_recommendation_fallback_uses_real_line_breaks(self):
        answer = generate_dialogue_response(
            "biryani",
            [],
            {"message_type": "food_request", "conversation_action": "new_request"},
            [
                {"dish_name": "Veg Biryani", "restaurant_name": "Spice House", "price": 180},
                {"dish_name": "Paneer Biryani", "restaurant_name": "Food Corner", "price": 210},
            ],
        )
        self.assertEqual(answer.count("\n"), 2)
        self.assertNotIn("\\n", answer)


if __name__ == "__main__":
    unittest.main()
