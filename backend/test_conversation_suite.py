
from agent.conversation_understanding import understand_conversation_change


def make_preferences(**overrides):
    preferences = {
        "city": "Hyderabad",
        "diet": None,
        "allergens": [],
        "max_price": None,
        "spice_level": None,
        "jain_friendly": False,
        "egg_allowed": True,
        "cuisine": None,
        "food_intent": "biryani",
        "message_type": "food_request"
    }
    preferences.update(overrides)
    return preferences


tests = [
    {
        "name": "Add vegetarian preference",
        "previous": make_preferences(),
        "updated": make_preferences(diet="veg"),
        "message": "Something vegetarian",
        "expected": "refinement"
    },
    {
        "name": "Correct nonveg to veg",
        "previous": make_preferences(diet="nonveg"),
        "updated": make_preferences(diet="veg"),
        "message": "Actually, vegetarian",
        "expected": "correction"
    },
    {
        "name": "Change biryani to pizza",
        "previous": make_preferences(),
        "updated": make_preferences(food_intent="pizza"),
        "message": "Actually, I want pizza",
        "expected": "new_request"
    },
    {
        "name": "General conversation",
        "previous": make_preferences(message_type="general"),
        "updated": make_preferences(message_type="general"),
        "message": "What is MCP?",
        "expected": "general"
    },
    {
        "name": "Broad request clears old food intent",
        "previous": make_preferences(),
        "updated": make_preferences(diet="veg", food_intent=None),
        "message": "Suggest something vegetarian in Hyderabad",
        "expected": "new_request"
    },
    {
        "name": "Add budget",
        "previous": make_preferences(),
        "updated": make_preferences(max_price=200),
        "message": "Under 200 rupees",
        "expected": "refinement"
    },
    {
        "name": "Change spice preference",
        "previous": make_preferences(),
        "updated": make_preferences(spice_level="high"),
        "message": "Make it spicy",
        "expected": "refinement"
    }
]

passed = 0

print("\n========== CONVERSATION TEST SUITE ==========\n")

for test in tests:
    result = understand_conversation_change(
        message=test["message"],
        previous_preferences=test["previous"],
        updated_preferences=test["updated"]
    )

    actual = result["conversation_action"]
    success = actual == test["expected"]

    if success:
        passed += 1

    print(f"{'PASS' if success else 'FAIL'}: {test['name']}")
    print(f"  Expected: {test['expected']}")
    print(f"  Actual:   {actual}")
    print()

print("=============================================")
print(f"RESULT: {passed}/{len(tests)} tests passed")
print("=============================================")
