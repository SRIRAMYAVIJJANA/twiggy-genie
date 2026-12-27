from agent.conversation_understanding import understand_conversation_change

previous = {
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

updated = {
    **previous,
    "diet": "veg",
    "food_intent": None
}

result = understand_conversation_change(
    message="Suggest something vegetarian in Hyderabad",
    previous_preferences=previous,
    updated_preferences=updated
)

print("\nConversation understanding result:")
print(result)