"""Offline safety tests for Twiggy's MCP action planner."""

import json
import os
import unittest
from unittest.mock import patch

from agent.dialogue_engine import plan_mcp_action


CANDIDATES = [{"dish_id": "dish-1", "dish_name": "Veg Biryani"}]
CART = [{"dish_id": "dish-1", "dish_name": "Veg Biryani", "quantity": 2}]


class MCPPlannerTests(unittest.TestCase):
    def plan(self, payload, candidates=None, cart=None):
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        with patch.dict(os.environ, {"GROQ_API_KEY": "offline-test-key"}):
            with patch("agent.dialogue_engine._groq_completion", return_value=raw):
                return plan_mcp_action(
                    "please update my cart",
                    candidates=CANDIDATES if candidates is None else candidates,
                    cart_items=CART if cart is None else cart,
                )

    def test_adds_only_a_supplied_candidate(self):
        self.assertEqual(
            self.plan({"action": "add_item", "dish_id": "dish-1", "quantity": 2}),
            {"type": "add_item", "dish_id": "dish-1", "quantity": 2, "clarification": None},
        )

    def test_rejects_invented_candidate_id(self):
        self.assertIsNone(self.plan({"action": "add_item", "dish_id": "invented"}))

    def test_rejects_invented_cart_id(self):
        self.assertIsNone(self.plan({"action": "remove_item", "dish_id": "invented"}))

    def test_accepts_double_and_triple_quantities(self):
        for quantity in ("double", "triple"):
            with self.subTest(quantity=quantity):
                result = self.plan({
                    "action": "set_quantity", "dish_id": "dish-1", "quantity": quantity
                })
                self.assertEqual(result["quantity"], quantity)

    def test_accepts_valid_absolute_quantity(self):
        result = self.plan({
            "action": "set_quantity", "dish_id": "dish-1", "quantity": 5
        })
        self.assertEqual(result["quantity"], 5)

    def test_invalid_set_quantity_requests_clarification(self):
        for quantity in (0, 21, True, "five", [], None):
            with self.subTest(quantity=quantity):
                result = self.plan({
                    "action": "set_quantity", "dish_id": "dish-1", "quantity": quantity
                })
                self.assertEqual(result["type"], "none")
                self.assertTrue(result["clarification"])

    def test_invalid_add_quantity_defaults_to_one(self):
        result = self.plan({
            "action": "add_item", "dish_id": "dish-1", "quantity": True
        })
        self.assertEqual(result["quantity"], 1)

    def test_malformed_json_is_rejected(self):
        self.assertIsNone(self.plan("{not valid json"))

    def test_non_object_json_is_rejected(self):
        self.assertIsNone(self.plan(["add_item", "dish-1"]))

    def test_invalid_action_types_are_rejected(self):
        for action in (None, [], {}, 7, "place_order", "cancel_order"):
            with self.subTest(action=action):
                self.assertIsNone(self.plan({"action": action, "dish_id": "dish-1"}))

    def test_none_action_returns_bounded_clarification(self):
        result = self.plan({
            "action": "none", "clarification": "x" * 400
        })
        self.assertEqual(result["type"], "none")
        self.assertEqual(len(result["clarification"]), 240)

    def test_view_and_preview_actions_are_allowed(self):
        for action in ("view_cart", "preview_order"):
            with self.subTest(action=action):
                self.assertEqual(self.plan({"action": action})["type"], action)

    def test_missing_groq_key_skips_planner(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("agent.dialogue_engine._groq_completion") as completion:
                self.assertIsNone(plan_mcp_action("show cart"))
                completion.assert_not_called()


if __name__ == "__main__":
    unittest.main()
