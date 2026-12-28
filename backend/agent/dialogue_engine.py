"""Context-aware response generation for Twiggy Genie.

This module only controls conversational wording. It does not select dishes,
change recommendation filters, or perform ordering actions.
"""

import re


def _last_assistant_message(history):
    for item in reversed(history or []):
        if item.get("role") == "assistant":
            return (item.get("content") or "").strip()
    return ""


def _last_user_message(history):
    for item in reversed(history or []):
        if item.get("role") == "user":
            return (item.get("content") or "").strip()
    return ""


def _recommendation_intro(user_message, preferences, recommendations):
    intent = preferences.get("food_intent")
    cuisine = preferences.get("cuisine")
    message_type = preferences.get("message_type")

    if message_type == "availability":
        return "Here's what I found available with the details you've given me:"

    if intent:
        return f"I found a few options for {intent}. Have a look:"
    if cuisine:
        return f"Here are a few {cuisine.lower()} options worth checking out:"
    if user_message and re.search(r"\\b(hungry|craving|starving)\\b", user_message, re.I):
        return "Let's sort that hunger out. These options are available:"
    return "Here are some options you can choose from:"


def _format_recommendations(recommendations):
    lines = []
    for dish in recommendations:
        name = dish.get("dish_name") or "Dish"
        restaurant = dish.get("restaurant_name") or "Restaurant"
        price = dish.get("price")
        rating = dish.get("dish_rating")

        line = f"• {name} at {restaurant}"
        if price is not None:
            line += f" — ₹{price}"
        if rating is not None:
            line += f" (Rating: {rating})"
        lines.append(line)

    return "\\n".join(lines)


def _small_talk_response(message, history):
    text = (message or "").strip().lower()
    previous_assistant = _last_assistant_message(history)

    if re.fullmatch(r"(thanks|thank you|thx|thankyou)[!. ]*", text):
        return "You're welcome! 😊 Anything else you'd like to explore?"
    if re.fullmatch(r"(bye|goodbye|see you|talk later)[!. ]*", text):
        return "See you soon! 👋 I'll be here whenever you're ready for your next food adventure."
    if re.fullmatch(r"(how are you|how are you doing)[?.! ]*", text):
        return "Doing well, thanks for asking! 😊 More importantly, how's your day going?"
    if re.fullmatch(r"(what can you do|help|what do you do)[?.! ]*", text):
        return (
            "I can chat with you, help narrow down a food craving, find dishes "
            "by cuisine or budget, check availability, and help you build an order. "
            "If you have an allergy, tell me so I can treat it as a restriction."
        )
    if re.fullmatch(r"(ok|okay|cool|got it|alright|fine)[!. ]*", text):
        if previous_assistant:
            return "Sounds good. Want to keep going, or is there something else on your mind?"
        return "Sounds good 😊 What are you in the mood for?"
    if re.fullmatch(r"(no|nope|nah)[!. ]*", text):
        if "would you like" in previous_assistant.lower() or "shall i" in previous_assistant.lower():
            return "No problem. We can leave that there. What would you prefer instead?"
        return "Alright. Tell me what you'd rather do, and we'll go from there."
    if re.search(r"\\b(bored|nothing to do)\\b", text):
        return "I get that. Want to chat for a bit, or should I tempt you with something good to eat? 😄"
    if re.search(r"\\b(sad|upset|tired|rough day|bad day)\\b", text):
        return "Sorry it's been one of those days. We don't have to jump straight into food—want to tell me what's going on?"
    if re.search(r"\\b(thank|appreciate)\\b", text):
        return "Of course 😊 Happy to help. What would you like to do next?"
    return None


def _no_results_response(preferences):
    city = preferences.get("city")
    intent = preferences.get("food_intent")
    cuisine = preferences.get("cuisine")

    if city and intent:
        return (
            f"I couldn't find a matching option for {intent} in {city} "
            "with the current filters. We can keep the dish and loosen one "
            "of the filters, or try a different dish."
        )
    if city and cuisine:
        return (
            f"I couldn't find a matching {cuisine.lower()} option in {city} "
            "with the current filters. Want to try another cuisine or adjust "
            "a filter such as price or spice level?"
        )
    if city:
        return (
            f"I couldn't find a match in {city} with the current filters. "
            "Would you like to try a different dish or relax one of the filters?"
        )
    return "I can look for that. Which city should I search in?"


def generate_dialogue_response(
    user_message,
    conversation_history=None,
    preferences=None,
    recommendations=None
):
    """Generate a context-aware response without changing food-safety logic."""
    preferences = preferences or {}
    recommendations = recommendations or []
    message = (user_message or "").strip()
    message_type = preferences.get("message_type")

    if message_type == "greeting":
        return (
            "Hey! 👋 Good to see you. How's your day going? "
            "And if you're hungry, what are you in the mood for?"
        )

    if preferences.get("confirmation"):
        return (
            "Absolutely 😊 What would you like to change? "
            "You can tell me a different dish, cuisine, budget, or spice level."
        )

    if message_type == "general":
        small_talk = _small_talk_response(message, conversation_history)
        if small_talk:
            return small_talk

        if re.search(r"\\b(hungry|craving|want something to eat)\\b", message, re.I):
            return "I can help with that 😋 Are you thinking of something specific, or should we explore a few options?"
        return (
            "I'm listening 😊 We can talk, figure out what you're craving, "
            "or look at food options whenever you're ready. What's on your mind?"
        )

    if not recommendations:
        return _no_results_response(preferences)

    intro = _recommendation_intro(message, preferences, recommendations)
    return intro + "\\n" + _format_recommendations(recommendations)
