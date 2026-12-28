
from typing import Any

import numpy as np

# Reuse the local semantic model exported by semantic_search.py.
from semantic_search import model


PREFERENCE_KEYS = (
    "city",
    "diet",
    "allergens",
    "max_price",
    "spice_level",
    "jain_friendly",
    "egg_allowed",
    "cuisine",
    "meal_period",
    "food_intent",
)


def values_equal(first: Any, second: Any) -> bool:
    if isinstance(first, list) and isinstance(second, list):
        return set(first) == set(second)

    return first == second


def get_changed_preferences(previous, updated):
    changed = []
    cleared = []

    for key in PREFERENCE_KEYS:
        old_value = previous.get(key)
        new_value = updated.get(key)

        if values_equal(old_value, new_value):
            continue

        if new_value is None or new_value == []:
            cleared.append(key)
        else:
            changed.append(key)

    return changed, cleared


def calculate_intent_similarity(old_intent, new_intent):
    if not old_intent or not new_intent:
        return None

    try:
        embeddings = model.encode(
            [old_intent, new_intent],
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        return float(
            np.dot(embeddings[0], embeddings[1])
        )

    except Exception:
        # If similarity calculation fails, conversation handling
        # can still continue using the preference changes.
        return None


def understand_conversation_change(
    message,
    previous_preferences,
    updated_preferences,
    previous_assistant_message=None,
    similarity_threshold=0.55
):
    previous_preferences = previous_preferences or {}
    updated_preferences = updated_preferences or {}

    old_intent = previous_preferences.get("food_intent")
    new_intent = updated_preferences.get("food_intent")

    changed, cleared = get_changed_preferences(
        previous_preferences,
        updated_preferences
    )

    similarity = calculate_intent_similarity(
        old_intent,
        new_intent
    )

    message_type = updated_preferences.get("message_type")

    if message_type not in ("food_request", "availability"):
        action = "general"

    elif old_intent and not new_intent and "food_intent" in cleared:
        action = "new_request"

    elif new_intent and not old_intent:
        action = "new_request"

    elif (
        old_intent
        and new_intent
        and similarity is not None
        and similarity < similarity_threshold
    ):
        action = "new_request"

    elif (
        previous_assistant_message
        and "?" in previous_assistant_message
        and changed
    ):
        action = "answer"

    elif any(
        previous_preferences.get(key) is not None
        for key in changed
    ):
        action = "correction"

    else:
        action = "refinement"

    return {
        "conversation_action": action,
        "changed_preferences": changed,
        "cleared_preferences": cleared,
        "clear_food_intent": action == "new_request",
        "intent_similarity": similarity,
        "needs_clarification": False,
        "clarification_question": None
    }
