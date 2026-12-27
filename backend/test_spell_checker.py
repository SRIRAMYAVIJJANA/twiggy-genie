import unittest

from spell_checker import correct_food_spelling


class SpellCheckerTests(unittest.TestCase):
    def test_corrects_known_food_aliases(self):
        corrected, changes = correct_food_spelling("I want biriyani")
        self.assertEqual(corrected, "I want biryani")
        self.assertTrue(changes)

    def test_corrects_known_city_aliases(self):
        corrected, _ = correct_food_spelling("Find food in hydrabad")
        self.assertEqual(corrected, "Find food in Hyderabad")

    def test_preserves_allergen_and_negation_language(self):
        message = "no peanuts, no dairy, not jain, avoid eggs"
        corrected, _ = correct_food_spelling(message)
        self.assertEqual(corrected, message)

    def test_preserves_quantities_and_currency(self):
        message = "add 2 biriyani under 500 rupees"
        corrected, _ = correct_food_spelling(message)
        self.assertEqual(corrected, "add 2 biryani under 500 rupees")

    def test_preserves_unknown_words_when_no_close_food_match(self):
        message = "please show me something unusual"
        corrected, _ = correct_food_spelling(message)
        self.assertEqual(corrected, message)


if __name__ == "__main__":
    unittest.main()
