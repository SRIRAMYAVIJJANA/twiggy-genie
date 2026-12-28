import unittest

from agent.llm import (
    default_preferences,
    detect_cuisine,
    extract_food_intent,
    update_preferences,
)
from spell_checker import correct_food_spelling


class MealRequestParsingTests(unittest.TestCase):
    def test_casual_address_is_not_treated_as_a_dish(self):
        message = "brooo suggest me some good jain lunch"
        self.assertIsNone(extract_food_intent(message))

    def test_jain_lunch_starts_a_fresh_food_search(self):
        preferences = default_preferences()
        preferences.update({
            "city": "Bengaluru",
            "cuisine": "Desserts",
            "food_intent": "gulab jamun",
            "message_type": "food_request",
        })

        update_preferences(
            "brooo suggest me some good jain lunch",
            preferences
        )

        self.assertEqual(preferences["city"], "Bengaluru")
        self.assertTrue(preferences["jain_friendly"])
        self.assertIsNone(preferences["cuisine"])
        self.assertIsNone(preferences["food_intent"])
        self.assertEqual(preferences["message_type"], "food_request")

    def test_negated_sweets_clear_dessert_category(self):
        self.assertIsNone(detect_cuisine("I want lunch, not sweet"))
        self.assertEqual(detect_cuisine("something sweet"), "Desserts")

    def test_budget_survives_food_refinement(self):
        preferences = default_preferences()
        preferences.update({
            "city": "Bengaluru",
            "max_price": 200,
            "message_type": "food_request",
        })

        update_preferences("something sweet", preferences)

        self.assertEqual(preferences["max_price"], 200)
        self.assertEqual(preferences["cuisine"], "Desserts")

    def test_common_lunch_typo_is_corrected(self):
        corrected, changes = correct_food_spelling(
            "i want lucnch not sweet",
            allow_fuzzy=True,
        )

        self.assertIn("lunch", corrected.lower())
        self.assertTrue(changes)

    def test_common_food_typos_are_corrected(self):
        for message, expected in (
            ("find chiken biryani", "chicken biryani"),
            ("paner dosa", "paneer dosa"),
            ("rasmalie", "rasmalai"),
        ):
            with self.subTest(message=message):
                corrected, _ = correct_food_spelling(message)
                self.assertEqual(corrected.lower(), expected)

    def test_misspelled_menu_item_is_classified_as_food(self):
        preferences = default_preferences()
        preferences["city"] = "Bengaluru"

        update_preferences("show me rasmalie", preferences)

        self.assertEqual(preferences["message_type"], "food_request")
        self.assertEqual(preferences["food_intent"], "rasmalai")

    def test_negation_and_allergen_terms_are_not_rewritten(self):
        corrected, _ = correct_food_spelling("no peanuts, not spicy")
        self.assertEqual(corrected, "no peanuts, not spicy")


if __name__ == "__main__":
    unittest.main()
