import unittest

from agent.llm import default_preferences, extract_food_intent, update_preferences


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


if __name__ == "__main__":
    unittest.main()
