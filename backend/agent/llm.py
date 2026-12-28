
import re
from copy import deepcopy

from spell_checker import correct_food_spelling, is_food_term

from normalization import normalize_city
from agent.conversation_understanding import understand_conversation_change


# =========================================================
# DEFAULT SESSION PREFERENCES
# =========================================================

def default_preferences():
    return {
        "city": None,
        "diet": None,
        "allergens": [],
        "max_price": None,
        "spice_level": None,
        "jain_friendly": False,
        "egg_allowed": True,
        "cuisine": None,
        "max_delivery_minutes": None,
        "food_intent": None,
        "meal_period": None,
        "needs_location_city": False,
        "message_type": "general",
    }


# =========================================================
# GENERAL HELPERS
# =========================================================

def clean_message(message):
    return (message or "").strip()


def is_greeting(message):
    message = clean_message(message).lower()

    return bool(
        re.fullmatch(
            r"(?:h+i+|h+e+l+o+|h+e+y+|"
            r"good\s+morning|good\s+afternoon|good\s+evening)"
            r"[!. ]*",
            message
        )
    )


def is_confirmation(message, previous_assistant_message):
    message = clean_message(message).lower()
    previous = (previous_assistant_message or "").lower()

    affirmative = bool(
        re.fullmatch(
            r"(yes|yeah|yep|sure|okay|ok|please|of course)[!. ]*",
            message
        )
    )

    assistant_asked_to_change = (
        "would you like to try changing a filter" in previous
        or "would you like to try another location" in previous
        or "which city should i search" in previous
    )

    return affirmative and assistant_asked_to_change


def get_intent_tokens(intent):
    return set(
        re.findall(r"\b[a-z0-9]+\b", (intent or "").lower())
    )


def is_new_food_intent(previous_intent, current_intent):

    if not previous_intent or not current_intent:
        return False

    previous_tokens = get_intent_tokens(previous_intent)
    current_tokens = get_intent_tokens(current_intent)

    if not previous_tokens or not current_tokens:
        return False

    overlap = len(previous_tokens & current_tokens)

    similarity = overlap / len(
        previous_tokens | current_tokens
    )

    return similarity < 0.5


# =========================================================
# MESSAGE TYPE DETECTION
# =========================================================

def is_availability_question(message, current_price=None):

    message = message.lower()

    availability_words = re.search(
        r"\b(available|availability|nothing|anything|"
        r"what do i have|what is there|what's there)\b",
        message
    )

    price_reference = (
        current_price is not None
        or re.search(
            r"\b(price|budget|under|below|less than|"
            r"this price|that price|same price)\b",
            message
        )
    )

    question_context = re.search(
        r"\b(what|which|is there|are there|do i have|"
        r"can i get|anything|nothing)\b",
        message
    )

    return bool(
        availability_words
        and (price_reference or question_context)
    )


# =========================================================
# CITY DETECTION
# =========================================================

def detect_city(message):

    words = re.findall(r"[a-zA-Z]+", message)

    for size in range(min(4, len(words)), 0, -1):

        for i in range(len(words) - size + 1):

            candidate = " ".join(words[i:i + size])

            try:
                city = normalize_city(candidate)

                if city:
                    return city, candidate

            except (ValueError, TypeError):
                continue

    return None, None


# Keep the user's actual location separate from the finite set of cities
# currently covered by the restaurant database.
def detect_mentioned_location(message):
    text = clean_message(message)
    stop_words = {
        "the", "a", "an", "my", "your", "our", "their", "this", "that",
        "me", "here", "there", "nearby", "mood", "area", "home", "work", "please",
        "office", "general", "love", "mind", "food", "restaurant",
        "restaurants", "city", "place", "something", "anywhere",
        "for", "with", "and", "but", "tonight", "today", "tomorrow",
        "dinner", "lunch", "breakfast", "snack", "snacks", "biryani",
        "pizza", "burger", "pasta", "dosa", "idli", "thali",
        "suggest", "recommend", "find", "show", "get", "order",
        "under", "within", "available", "availability"
    }

    match = re.search(
        r"\b(?:in|at|near|around|from|to|about)\s+"
        r"([a-z][a-z'-]*(?:\s+[a-z][a-z'-]*){0,2})",
        text,
        re.IGNORECASE
    )
    if not match:
        return None

    words = match.group(1).split()
    location_words = []

    for word in words:
        if word.lower() in stop_words:
            break
        location_words.append(word)

    if not location_words or location_words[0].lower() in stop_words:
        return None

    return " ".join(location_words).strip().title()


def is_food_knowledge_question(message):
    text = (message or "").strip().lower()

    asks_for_explanation = bool(re.search(
        r"\b(special|famous|known for|history|origin|"
        r"ingredients?|made of|prepared|cooked|"
        r"why|how|explain|tell me about)\b",
        text
    ))
    mentions_food_subject = bool(re.search(
        r"\b(food|cuisine|dish|dishes|meal|meals|"
        r"biryani|pizza|burger|pasta|dosa|idli|thali|"
        r"dessert|desserts|sweet|sweets|restaurant|restaurants)\b",
        text
    ))
    asks_for_action = bool(re.search(
        r"\b(recommend|suggest|find|show|get me|order|"
        r"available|availability|deliver|buy)\b",
        text
    ))

    return asks_for_explanation and mentions_food_subject and not asks_for_action


# =========================================================
# DIET DETECTION
# =========================================================

def detect_diet(message):

    message = message.lower()

    if re.search(
        r"\b(eggetarian|egg[- ]itarian)\b",
        message
    ):
        return "egg"

    if re.search(
        r"\b(non[- ]?veg|nonvegetarian|non vegetarian)\b",
        message
    ):
        return "nonveg"

    if re.search(
        r"\b(vegetarian|pure veg|veg only|veg)\b",
        message
    ):
        return "veg"

    return None


# =========================================================
# ALLERGEN DETECTION
# =========================================================

def detect_allergens(message):

    message = message.lower()

    restriction_present = re.search(
        r"\b(allerg\w*|intoleran\w*|without|avoid|"
        r"exclude|no|free)\b",
        message
    )

    if not restriction_present:
        return []

    patterns = {
        "peanut": (
            r"\b(peanuts?|groundnuts?)\b"
        ),
        "tree_nut": (
            r"\b(tree nuts?|cashews?|almonds?|"
            r"walnuts?|pistachios?)\b"
        ),
        "dairy": (
            r"\b(milk|dairy|lactose|cheese|butter)\b"
        ),
        "gluten": (
            r"\b(gluten|wheat|bread)\b"
        ),
        "soy": (
            r"\b(soy|soya|soybeans?)\b"
        ),
        "shellfish": (
            r"\b(shellfish|prawns?|shrimps?|"
            r"crabs?|lobsters?)\b"
        ),
        "egg": (
            r"\b(eggs?|egg allergy)\b"
        ),
    }

    return [
        name
        for name, pattern in patterns.items()
        if re.search(pattern, message)
    ]


# =========================================================
# PRICE DETECTION
# =========================================================

def detect_price(message):

    match = re.search(
        r"\b(?:under|below|less than|within|max(?:imum)?|"
        r"budget(?: of)?)\s*₹?\s*(\d+)\b",
        message.lower()
    )

    if match:
        return int(match.group(1))

    return None


# =========================================================
# SPICE DETECTION
# =========================================================

def detect_delivery_time(message):
    match = re.search(
        r"\b(?:within|under|in|arrives? in|delivered? in|"
        r"gets? here in|reach(?:es)? in)\s+(\d+)\s*"
        r"(minutes?|mins?|hours?|hrs?)\b",
        message.lower()
    )

    if not match:
        return None

    value = int(match.group(1))
    unit = match.group(2)

    return value * 60 if unit.startswith(("hour", "hr")) else value


def detect_spice(message):

    message = message.lower()

    if re.search(
        r"\b(medium spicy|moderately spicy)\b",
        message
    ):
        return 3

    if re.search(
        r"\b(very spicy|extra spicy|extremely spicy)\b",
        message
    ):
        return 5

    if re.search(
        r"\b(mild|less spicy|not spicy)\b",
        message
    ):
        return 1

    if re.search(
        r"\b(spicy|hot)\b",
        message
    ):
        return 4

    return None


# =========================================================
# CUISINE DETECTION
# =========================================================

def detect_cuisine(message):

    from normalization import CUISINE_ALIASES

    text = message.lower()

    # "Not sweet" is an explicit correction away from desserts.
    if re.search(
        r"\b(?:not|no|without|don't want|do not want)\s+"
        r"(?:any\s+)?(?:sweet|sweets|dessert|desserts)\b",
        text
    ):
        return None

    # Treat positive sweet cravings as a request for the Desserts category.
    if re.search(r"\b(sweet|sweets|dessert|desserts)\b", text):
        return "Desserts"

    for alias, cuisine in CUISINE_ALIASES.items():

        if alias == "biryani":
            continue

        if re.search(
            rf"\b{re.escape(alias)}\b",
            message.lower()
        ):
            return cuisine

    return None

# =========================================================
# FOOD INTENT EXTRACTION
# =========================================================

def extract_food_intent(message, city_candidate=None):

    food_message = (message or "").lower()

    # Remove contractions.
    food_message = re.sub(
        r"\b(?:i|we|you|they|he|she|it)['’](?:m|re|ve|ll|d)\b",
        " ",
        food_message
    )

    # Remove common allergen expressions.
    food_message = re.sub(
        r"\b(?:allergic to|allergy to|intolerant to)\s+\w+\b",
        " ",
        food_message
    )

    # Remove noun-first allergy wording such as "peanut allergy" and
    # "I have a dairy allergy". Allergen detection happens separately,
    # so removing these words here does not relax the safety filters.
    food_message = re.sub(
        r"\b(?:peanuts?|groundnuts?|tree\s+nuts?|cashews?|almonds?|"
        r"walnuts?|pistachios?|milk|dairy|lactose|gluten|wheat|"
        r"soy|soya|shellfish|prawns?|shrimps?|crabs?|lobsters?|eggs?)"
        r"\s+allerg(?:y|ies)\b",
        " ",
        food_message
    )

    food_message = re.sub(
        r"\b\w+[- ]free\b",
        " ",
        food_message
    )

    # Remove detected city.
    if city_candidate:
        food_message = re.sub(
            r"\b" + re.escape(city_candidate.lower()) + r"\b",
            " ",
            food_message
        )

    # Remove price constraints.
    food_message = re.sub(
        r"\b(?:under|below|less than|within|max(?:imum)?|"
        r"budget(?: of)?)\s*₹?\s*\d+\b",
        " ",
        food_message
    )

    # Remove delivery-time constraints.
    food_message = re.sub(
        r"\b(?:that\s+)?(?:arrives?|gets?\s+here|"
        r"delivered?|reach(?:es)?)\s+(?:in\s+)?\d+\s*"
        r"(?:minutes?|mins?|hours?|hrs?)\b",
        " ",
        food_message
    )

    food_message = re.sub(
        r"\bwithin\s+\d+\s*(?:minutes?|mins?|hours?|hrs?)\b",
        " ",
        food_message
    )

    food_message = re.sub(
        r"\b(?:in|within)\s+\d+\s*"
        r"(?:minutes?|mins?|hours?|hrs?)\b",
        " ",
        food_message
    )

    # Remove spice preferences.
    food_message = re.sub(
        r"\b(?:very spicy|extra spicy|extremely spicy|"
        r"medium spicy|moderately spicy|less spicy|"
        r"not spicy|mild|spicy|hot)\b",
        " ",
        food_message
    )

    # Remove dietary preferences.
    food_message = re.sub(
        r"\b(?:eggetarian|egg[- ]itarian|non[- ]?veg|"
        r"nonvegetarian|non vegetarian|vegetarian|"
        r"pure veg|veg only|veg)\b",
        " ",
        food_message
    )

    # Remove Jain preference.
    food_message = re.sub(
        r"\bjain\b",
        " ",
        food_message
    )

    # Remove egg preferences.
    food_message = re.sub(
        r"\b(?:no eggs?|without eggs?|egg[- ]free|eggless|"
        r"eggs allowed|egg is okay|eggs are okay|with eggs?)\b",
        " ",
        food_message
    )

    # Remove allergen restrictions, including explicit "no allergens".
    food_message = re.sub(
        r"\b(?:without|avoid|exclude|no|allergic to|allergy to)\s+"
        r"(?:allergens?|peanuts?|groundnuts?|milk|dairy|lactose|"
        r"gluten|wheat|soy|soya|shellfish|prawns?|"
        r"shrimps?|eggs?|tree nuts?|cashews?|almonds?|"
        r"walnuts?|pistachios?)\b",
        " ",
        food_message
    )

    # Remove ordering instructions.
    food_message = re.sub(
        r"\b(?:place\s+an?\s+order|"
        r"order|buy|get\s+me|"
        r"i\s+would\s+like|i'd\s+like)\b",
        " ",
        food_message
    )

    # Remove conversational and grammatical words.
    food_message = re.sub(
        r"\b(?:bro+|brother|dude|man|mate|buddy|yaar|"
        r"i|me|my|we|you|"
        r"want|need|crave|craving|hungry|"
        r"give|show|find|recommend|suggest|"
        r"something|anything|some|maybe|"
        r"actually|now|please|"
        r"make|change|keep|"
        r"more|less|also|add|include|"
        r"with|without|in|at|from|near|around|"
        r"like|but|good|different|cheap|"
        r"what|which|where|when|why|who|how|"
        r"can|could|would|should|do|does|did|"
        r"is|are|am|have|has|had|"
        r"available|availability|"
        r"sweet|sweets|dessert|desserts|"
        r"options|option|food|dish|dishes|meals|"
        r"light|lunch|breakfast|dinner|meal|"
        r"for|the|a|an|of|to|it|this|that|there|any|"
        r"so|nothing|under|below|price|budget|"
        r"not|else|other)\b",
        " ",
        food_message
    )

    # Ignore business/order context words that are not dish names.
    food_message = re.sub(
        r"\b(?:office|team|colleagues|workplace|bulk|"
        r"order|orders|quantity|people|persons|servings?)\b",
        " ",
        food_message
    )

    # Normalize common plural dish words so "biryanis" matches
    # the menu term "biryani" without weakening multiword matching.
    food_message = re.sub(
        r"\bbiryanis\b",
        "biryani",
        food_message
    )

    # Remove numbers left over from delivery requests.
    food_message = re.sub(
        r"\b\d+\b",
        " ",
        food_message
    )

    # Normalize punctuation and whitespace.
    food_message = re.sub(
        r"[^a-z0-9\s]",
        " ",
        food_message
    )

    food_message = re.sub(
        r"\s+",
        " ",
        food_message
    ).strip()

    return food_message or None


# =========================================================
# APPLY ONE MESSAGE TO SESSION PREFERENCES
# =========================================================

def update_preferences(message, preferences):

    message, _ = correct_food_spelling(message)
    message = clean_message(message)

    if not message or is_greeting(message):
        return preferences

    current_city, city_candidate = detect_city(message)
    mentioned_location = detect_mentioned_location(message)
    if current_city:
        # A newly supplied supported city replaces any older unsupported
        # location in the active conversation context.
        preferences["mentioned_location"] = None
    elif mentioned_location:
        preferences["mentioned_location"] = mentioned_location
        # Never let an older supported city silently override a newer
        # explicitly mentioned unsupported location.
        preferences["city"] = None
    current_diet = detect_diet(message)
    current_allergens = detect_allergens(message)
    current_price = detect_price(message)
    current_spice = detect_spice(message)
    current_delivery_time = detect_delivery_time(message)
    current_cuisine = detect_cuisine(message)
    current_meal_period_match = re.search(r"\\b(breakfast|brunch|lunch|dinner)\\b", message, re.IGNORECASE)
    current_meal_period = current_meal_period_match.group(1).lower() if current_meal_period_match else None

    if current_meal_period:
        preferences["meal_period"] = current_meal_period
    preferences["needs_location_city"] = False

    food_message = extract_food_intent(
        message,
        city_candidate
    )

    previous_intent = preferences.get("food_intent")

    food_domain_cue = bool(
        any(is_food_term(token) for token in re.findall(r"[a-zA-Z]+", message))
        or re.search(
            r"\b(food|eat|eating|meal|meals|dish|dishes|"
            r"breakfast|brunch|lunch|dinner|snack|snacks|"
            r"restaurant|restaurants|menu|cuisine|hungry|"
            r"crav(?:e|ing)|biryani|pizza|burger|pasta|"
            r"dosa|idli|thali|dessert|desserts|sweet|sweets)\b",
            message,
            re.IGNORECASE
        )
        or current_cuisine
        or current_diet
        or current_allergens
    )

    new_food_request = (
        food_domain_cue
        and is_new_food_intent(previous_intent, food_message)
    )

    exploration_request = bool(
        re.search(
            r"\b(something else|something different|"
            r"anything else|different|else|another)\b",
            message,
            re.IGNORECASE
        )
    )

    broad_request_cue = bool(
        re.search(
            r"\b(suggest|recommend|find|show|looking for|get\s+me|"
            r"hungry|anything|something|craving|crave)\b",
            message,
            re.IGNORECASE
        )
    )

    # Explicit meal-period requests (for example, "Jain lunch") start
    # a fresh search even when no specific dish name is present. This also
    # clears stale category filters such as Desserts from the prior turn.
    meal_period_request = bool(
        re.search(
            r"\b(breakfast|brunch|lunch|dinner|snack|snacks)\b",
            message,
            re.IGNORECASE
        )
    )

    # A generic conversational phrase must not erase an active food
    # request. Reset only when the message carries independent food context.
    new_broad_request = (
        food_domain_cue
        and (
            exploration_request
            or meal_period_request
            or (
                broad_request_cue
                and not food_message
            )
            or (
                current_city
                and current_diet
            )
        )
    )

    availability_question = is_availability_question(
        message,
        current_price
    )

    # Reset temporary filters for a genuinely new request.
    if new_food_request or new_broad_request:
        preferences["spice_level"] = None
        preferences["cuisine"] = None
        # Keep an explicitly stated budget across a refinement such as
        # "under 200" followed by "something sweet".
        preferences["max_delivery_minutes"] = None
        preferences["food_intent"] = None

    if current_city:
        preferences["city"] = current_city

    if current_diet:
        preferences["diet"] = current_diet

    # Accumulate allergen restrictions.
    if current_allergens:
        preferences["allergens"] = list(
            dict.fromkeys(
                preferences.get("allergens", [])
                + current_allergens
            )
        )

    if current_price is not None:
        preferences["max_price"] = current_price

    if current_spice is not None:
        preferences["spice_level"] = current_spice

    if current_delivery_time is not None:
        preferences["max_delivery_minutes"] = current_delivery_time

    if current_cuisine:
        preferences["cuisine"] = current_cuisine

    # Jain preference.
    if re.search(
        r"\b(not jain|jain not required|non jain)\b",
        message,
        re.IGNORECASE
    ):
        preferences["jain_friendly"] = False

    elif re.search(
        r"\bjain\b",
        message,
        re.IGNORECASE
    ):
        preferences["jain_friendly"] = True

    # Egg preference.
    no_egg = re.search(
        r"\b(no eggs?|without eggs?|egg[- ]free|eggless)\b",
        message,
        re.IGNORECASE
    )

    with_egg = re.search(
        r"\b(eggs allowed|egg is okay|eggs are okay|with eggs?)\b",
        message,
        re.IGNORECASE
    )

    if no_egg:
        preferences["egg_allowed"] = False

    elif with_egg:
        preferences["egg_allowed"] = True

    has_food_preferences = any([
        current_diet,
        current_allergens,
        current_price is not None,
        current_spice is not None,
        current_delivery_time is not None,
        current_cuisine,
        re.search(r"\bjain\b", message, re.IGNORECASE),
        no_egg,
        with_egg
    ])

    if is_food_knowledge_question(message):
        preferences["message_type"] = "general"

    elif availability_question and food_domain_cue and not food_message:
        preferences["message_type"] = "availability"

    elif (
        has_food_preferences
        or (
            food_domain_cue
            and (
                food_message
                or broad_request_cue
                or exploration_request
                or availability_question
            )
        )
    ):
        preferences["message_type"] = "food_request"

    else:
        preferences["message_type"] = "general"

    # Only save an extracted phrase as an active search intent when this
    # message is actually being handled as a food recommendation request.
    # Food knowledge questions should remain conversational.
    if preferences["message_type"] == "food_request" and food_domain_cue and food_message:
        preferences["food_intent"] = food_message

    return preferences


# =========================================================
# CONVERSATION CONTEXT
# =========================================================

def is_contextual_food_followup(message, previous_preferences, previous_assistant_message):
    """Recognize short food follow-ups only when the immediately preceding
    turn was a food search and the assistant was still discussing food options.
    """
    text = clean_message(message).lower()
    previous = (previous_assistant_message or "").lower()

    if previous_preferences.get("message_type") not in (
        "food_request",
        "availability"
    ):
        return False

    followup = bool(re.fullmatch(
        r"(?:another one|another option|more options|"
        r"anything else|something else|something different|"
        r"show me more|more|the other one|different one)[?.! ]*",
        text
    ))

    if not followup:
        return False

    food_context = bool(re.search(
        r"\b(?:dish|dishes|food|restaurant|restaurants|"
        r"recommendation|recommendations|options|menu|"
        r"couldn't find a match|could not find a match)\b",
        previous
    ))

    return food_context


def extract_preferences(user_message, conversation_history=None, previous_preferences=None):

    user_message, _ = correct_food_spelling(user_message)
    message = clean_message(user_message)
    # Authenticated conversations pass a compact persisted preference state.
    # Older conversations and anonymous sessions remain compatible by
    # rebuilding state from their available transcript.
    preferences = (
        deepcopy(previous_preferences)
        if isinstance(previous_preferences, dict)
        else default_preferences()
    )

    if not message:
        preferences["message_type"] = "general"
        return preferences

    if is_greeting(message):
        # A greeting changes the response style, not the user's saved food
        # preferences or active conversation context.
        preferences["message_type"] = "greeting"
        preferences["conversation_action"] = "general"
        return preferences

    history = conversation_history or []

    last_assistant_message = None

    for item in reversed(history):

        if item.get("role") == "assistant":
            last_assistant_message = item.get("content", "")
            break

    if is_confirmation(message, last_assistant_message):
        if "another location" in (last_assistant_message or "").lower():
            preferences["message_type"] = "food_request"
            preferences["needs_location_city"] = True
        else:
            preferences["message_type"] = "general"
        preferences["confirmation"] = True
        return preferences

    # Replay the transcript only when no persisted state snapshot exists.
    # This keeps anonymous/legacy sessions compatible while authenticated
    # sessions use the latest state rather than reinterpreting old turns.
    if not isinstance(previous_preferences, dict):
        for item in history:
            if item.get("role") != "user":
                continue

            previous_message = item.get("content", "")
            if previous_message:
                update_preferences(previous_message, preferences)

    previous_preferences = deepcopy(preferences)

    contextual_food_followup = is_contextual_food_followup(
        message,
        previous_preferences,
        last_assistant_message
    )

    update_preferences(
        message,
        preferences
    )

    # Short follow-ups such as "another option" inherit food intent only
    # when the immediately preceding exchange was already about food.
    if contextual_food_followup:
        preferences["message_type"] = "food_request"
        preferences["food_intent"] = previous_preferences.get("food_intent")

    # A city supplied as an answer to the assistant's location question is
    # a continuation of the active food search, not an unrelated city mention.
    current_city, _ = detect_city(message)
    mentioned_location = detect_mentioned_location(message)
    assistant_requested_city = bool(re.search(
        r"\b(city|which city|what city|location|where are you)\b",
        last_assistant_message or "",
        re.IGNORECASE
    ))

    if current_city and assistant_requested_city and previous_preferences.get("message_type") in ("food_request", "availability"):
        preferences["message_type"] = "food_request"
        preferences["food_intent"] = previous_preferences.get("food_intent")
        preferences["meal_period"] = previous_preferences.get("meal_period") or preferences.get("meal_period")
        preferences["needs_location_city"] = False

    # If the assistant explicitly asked for a city, accept a concise bare
    # place-name answer (for example, "Tirupati") even without "in/near".
    if (
        assistant_requested_city
        and not current_city
        and not mentioned_location
        and re.fullmatch(r"[a-z][a-z '\-]{1,39}", message, re.IGNORECASE)
    ):
        mentioned_location = message.strip().title()
        preferences["mentioned_location"] = mentioned_location
        preferences["city"] = None

    if (
        (current_city or mentioned_location)
        and previous_preferences.get("food_intent")
        and assistant_requested_city
    ):
        preferences["message_type"] = "food_request"
        preferences["food_intent"] = previous_preferences.get("food_intent")

    transition = understand_conversation_change(
        message=message,
        previous_preferences=previous_preferences,
        updated_preferences=preferences,
        previous_assistant_message=last_assistant_message
    )

    preferences["conversation_action"] = transition["conversation_action"]
    preferences["needs_clarification"] = transition["needs_clarification"]
    preferences["clarification_question"] = transition["clarification_question"]

    if transition["conversation_action"] == "general":
        preferences["message_type"] = "general"
        # Drop temporary search constraints after a genuine topic change.
        # Keep standing dietary/allergen preferences and the supported city.
        preferences["food_intent"] = None
        preferences["spice_level"] = None
        preferences["cuisine"] = None
        preferences["max_price"] = None
        preferences["max_delivery_minutes"] = None
        preferences["mentioned_location"] = None

    previous_response_was_no_results = (
        last_assistant_message
        and "couldn't find matching dishes"
        in last_assistant_message.lower()
    )

    current_city, current_city_candidate = detect_city(message)
    current_spice = detect_spice(message)

    current_food_intent = extract_food_intent(
        message,
        current_city_candidate
    )

    if (
        previous_response_was_no_results
        and current_spice is not None
        and not current_food_intent
    ):
        preferences["food_intent"] = None
        preferences["message_type"] = "food_request"

    return preferences


# =========================================================
# RESPONSE GENERATION
# =========================================================

def generate_response(
    user_message,
    conversation_history,
    preferences,
    recommendations
):
    """Keep the existing API while delegating wording to the dialogue layer."""
    from agent.dialogue_engine import generate_dialogue_response

    return generate_dialogue_response(
        user_message=user_message,
        conversation_history=conversation_history,
        preferences=preferences,
        recommendations=recommendations
    )
