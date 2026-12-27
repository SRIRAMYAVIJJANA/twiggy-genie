from agent.llm import extract_preferences

test_messages = [
    "Craving something cheesy",
    "Something like biryani but less spicy",
    "Any good breakfast?",
    "I'm hungry, suggest something",
    "Maybe paneer",
    "Not that, something different",
    "Cheap food near me",
    "Hyd biryani under 200",
]

for message in test_messages:
    print("\n" + "=" * 60)
    print("MESSAGE:", message)

    preferences = extract_preferences(message)

    print("Food intent:", preferences.get("food_intent"))
    print("City:", preferences.get("city"))
    print("Diet:", preferences.get("diet"))
    print("Budget:", preferences.get("max_price"))
    print("Spice:", preferences.get("spice_level"))
    print("Cuisine:", preferences.get("cuisine"))
    print("Message type:", preferences.get("message_type"))