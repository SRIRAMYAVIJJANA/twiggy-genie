import unittest

from dietary_safety import validate_dish_constraints


class DietarySafetyTests(unittest.TestCase):
    def setUp(self):
        self.veg_dish = {
            "veg_type": "veg", "jain_friendly": True, "allergens": "dairy; wheat"
        }
        self.nonveg_dish = {
            "veg_type": "nonveg", "jain_friendly": False, "allergens": "egg; dairy"
        }

    def test_vegetarian_profile_is_a_preference(self):
        self.assertIsNone(validate_dish_constraints(
            self.nonveg_dish, {"diet": "veg", "allergens": []}
        ))

    def test_eggetarian_profile_is_a_preference(self):
        self.assertIsNone(validate_dish_constraints(
            self.nonveg_dish, {"diet": "eggetarian", "allergens": []}
        ))

    def test_nonvegetarian_profile_is_a_preference(self):
        self.assertIsNone(validate_dish_constraints(
            self.veg_dish, {"diet": "nonveg", "allergens": []}
        ))

    def test_jain_profile_blocks_non_jain_dish(self):
        result = validate_dish_constraints(
            self.nonveg_dish, {"diet": "jain", "allergens": []}
        )
        self.assertIsInstance(result, str)
        self.assertIn("Jain", result)

    def test_jain_profile_allows_verified_jain_dish(self):
        self.assertIsNone(validate_dish_constraints(
            self.veg_dish, {"diet": "jain", "allergens": []}
        ))

    def test_declared_allergen_conflict_is_blocked(self):
        result = validate_dish_constraints(
            self.nonveg_dish, {"diet": "nonveg", "allergens": ["dairy"]}
        )
        self.assertEqual(result["conflicting_allergens"], ["dairy"])

    def test_unknown_null_allergen_metadata_fails_closed(self):
        dish = {"veg_type": "veg", "jain_friendly": True, "allergens": None}
        result = validate_dish_constraints(
            dish, {"diet": "veg", "allergens": ["peanut"]}
        )
        self.assertIsInstance(result, str)
        self.assertIn("Unable to verify", result)

    def test_unknown_blank_allergen_metadata_fails_closed(self):
        dish = {"veg_type": "veg", "jain_friendly": True, "allergens": "  "}
        result = validate_dish_constraints(
            dish, {"diet": "veg", "allergens": ["peanut"]}
        )
        self.assertIsInstance(result, str)
        self.assertIn("Unable to verify", result)

    def test_explicit_empty_list_is_known_and_allowed(self):
        for allergens in ([], "[]"):
            with self.subTest(allergens=allergens):
                dish = {
                    "veg_type": "veg", "jain_friendly": True,
                    "allergens": allergens
                }
                self.assertIsNone(validate_dish_constraints(
                    dish, {"diet": "veg", "allergens": ["peanut"]}
                ))

    def test_allergen_aliases_and_json_lists_are_normalized(self):
        dish = {
            "veg_type": "veg", "jain_friendly": True,
            "allergens": '["milk", "wheat"]'
        }
        result = validate_dish_constraints(
            dish, {"diet": "veg", "allergens": ["dairy"]}
        )
        self.assertEqual(result["conflicting_allergens"], ["dairy"])

    def test_semicolon_separated_allergens_are_supported(self):
        result = validate_dish_constraints(
            self.veg_dish, {"diet": "nonveg", "allergens": ["gluten"]}
        )
        self.assertEqual(result["conflicting_allergens"], ["gluten"])


if __name__ == "__main__":
    unittest.main()
