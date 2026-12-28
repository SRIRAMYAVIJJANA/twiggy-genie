import unittest

from dietary_preferences import diet_preference_score


class DietPreferenceRankingTests(unittest.TestCase):
    def test_vegetarian_preference_ranks_veg_above_egg_and_nonveg(self):
        self.assertGreater(
            diet_preference_score({"veg_type": "veg"}, "veg"),
            diet_preference_score({"veg_type": "egg"}, "veg")
        )
        self.assertGreater(
            diet_preference_score({"veg_type": "egg"}, "veg"),
            diet_preference_score({"veg_type": "nonveg"}, "veg")
        )

    def test_nonveg_preference_ranks_nonveg_first(self):
        self.assertGreater(
            diet_preference_score({"veg_type": "nonveg"}, "nonveg"),
            diet_preference_score({"veg_type": "veg"}, "nonveg")
        )

    def test_preferences_do_not_exclude_other_diet_labels(self):
        self.assertEqual(diet_preference_score({"veg_type": "nonveg"}, "veg"), 0)
        self.assertEqual(diet_preference_score({"veg_type": "veg"}, "nonveg"), 0)

    def test_unknown_preference_does_not_change_ranking(self):
        self.assertEqual(diet_preference_score({"veg_type": "veg"}, None), 0)


if __name__ == "__main__":
    unittest.main()
