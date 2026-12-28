
import re
from math import radians, sin, cos, sqrt, atan2, ceil

from sqlalchemy import text
from database import engine
from fastapi import HTTPException

from dietary_preferences import diet_preference_score

from semantic_search import (
    search_semantic_dishes,
    get_base_name,
    normalize_text,
    get_query_tokens,
    correct_food_intent
)

# Used only for broader semantic requests without exact dish-name matches.
MIN_SEMANTIC_SCORE = 0.30


# =========================================================
# EXACT DISH MATCHING
# =========================================================

def find_exact_dishes(food_intent, dishes):
    """
    Find direct dish-name matches before semantic matching.

    Corrects spelling against the actual dish vocabulary first.

    Examples:
        biryani -> dishes containing biryani
        chicken biryani -> dishes containing both words
        paneer -> dishes containing paneer
    """

    corrected_intent = correct_food_intent(food_intent)

    query_tokens = get_query_tokens(corrected_intent)

    if not query_tokens:
        return []

    exact_matches = []

    for dish in dishes:

        base_name = get_base_name(
            dish["dish_name"]
        )

        name_tokens = set(
            normalize_text(base_name).split()
        )

        # Require all meaningful query tokens in the dish name.
        if query_tokens.issubset(name_tokens):
            exact_matches.append(dish)

    return exact_matches


# =========================================================
# REMOVE DUPLICATE SERVING VARIANTS
# =========================================================

def deduplicate_dishes(dishes):
    """
    Remove serving variants from the same restaurant,
    but retain the same dish from different restaurants.
    """

    unique_dishes = []
    seen_dishes = set()

    for dish in dishes:

        base_name = get_base_name(
            dish["dish_name"]
        )

        unique_key = (
            dish["restaurant_id"],
            normalize_text(base_name)
        )

        if unique_key in seen_dishes:
            continue

        seen_dishes.add(unique_key)
        unique_dishes.append(dish)

    return unique_dishes


# =========================================================
# RECOMMENDATION ENGINE
# =========================================================

def recommend_dishes(
    city=None,
    diet=None,
    excluded_allergens=None,
    max_price=None,
    spice_level=None,
    jain_friendly=None,
    egg_allowed=True,
    open_only=True,
    cuisine=None,
    restaurant_ids=None,
    food_intent=None,
    message_type="food_request",
    origin_latitude=None,
    origin_longitude=None,
    max_delivery_minutes=None,
    meal_period=None
):

    query = """
        SELECT
            d.id,
            d.name AS dish_name,
            d.veg_type,
            d.jain_friendly,
            d.allergens AS allergens,
            d.price,
            d.spice_level,
            d.rating AS dish_rating,
            d.prep_minutes,
            r.id AS restaurant_id,
            r.name AS restaurant_name,
            r.city,
            r.rating AS restaurant_rating,
            r.is_open,
            r.cuisine,
            r.lat AS restaurant_latitude,
            r.lng AS restaurant_longitude
        FROM dishes d
        JOIN restaurants r
            ON d.restaurant_id = r.id
        WHERE 1=1
    """

    params = {}

    # -----------------------------------------------------
    # RESTAURANT OPEN STATUS
    # -----------------------------------------------------

    if open_only:
        query += " AND r.is_open = TRUE"

    # -----------------------------------------------------
    # RESTAURANT OR CITY FILTERING
    # -----------------------------------------------------

    if restaurant_ids:

        query += """
            AND r.id = ANY(CAST(:restaurant_ids AS text[]))
        """

        params["restaurant_ids"] = restaurant_ids

    elif city:

        query += """
            AND LOWER(r.city) = LOWER(:city)
        """

        params["city"] = city

    else:

        raise HTTPException(
            status_code=400,
            detail="Please provide a city or current location."
        )

    # -----------------------------------------------------
    # CUISINE FILTER
    # -----------------------------------------------------

    if cuisine == "Desserts":
        # Dessert is a dish category, not a restaurant cuisine.
        # Restaurant cuisine labels describe the restaurant's broader menu,
        # so filtering r.cuisine here can hide valid dessert dishes or return
        # unrelated dishes from restaurants tagged as Desserts.
        query += """
            AND LOWER(d.name) ~* :dessert_pattern
        """
        params["dessert_pattern"] = (
            r"(^|[^a-z])(rasmalai|gulab[[:space:]-]+jamun|"
            r"jalebi|kheer|payasam|ladoo|laddu|halwa|barfi|"
            r"kulfi|ice[[:space:]-]+cream|brownie|cake|"
            r"rabri|phirni|rasgulla|pudding|pastry|mithai|"
            r"modak|peda|sandesh|shrikhand)([^a-z]|$)"
        )

    elif cuisine:
        query += """
            AND LOWER(r.cuisine) = LOWER(:cuisine)
        """
        params["cuisine"] = cuisine

    # -----------------------------------------------------
    # MEAL-PERIOD FILTER
    # -----------------------------------------------------
    # Infer only recognizable breakfast menu items; do not label arbitrary
    # dishes as breakfast based on the time of day.
    if meal_period == "breakfast":
        query += " AND LOWER(d.name) ~* :breakfast_pattern"
        params["breakfast_pattern"] = (
            r"(^|[^a-z])(idli|idly|dosa|dosai|uttapam|uthappam|"
            r"upma|poha|aval|pongal|ven\\s+pongal|vada|medu\\s+vada|"
            r"vadai|appam|appe|puttu|pesarattu|paratha|parotta|"
            r"puri|poori|chole\\s+bhature|bhatura|thepla|"
            r"omelette|omelet|toast|pancake|waffle|oats|porridge|"
            r"sandwich|cornflakes)([^a-z]|$)"
        )

    # -----------------------------------------------------
    # DIETARY PREFERENCES
    # -----------------------------------------------------
    # General veg/non-veg labels are ranking preferences. Jain is
    # different: it is an explicit preparation restriction and must
    # only return dishes verified as Jain-friendly.
    if jain_friendly:
        query += " AND d.jain_friendly IS TRUE"

    # -----------------------------------------------------
    # EGG RESTRICTION
    # -----------------------------------------------------

    if not egg_allowed:

        query += """
            AND d.veg_type != 'egg'
            AND COALESCE(d.allergens, '')
                !~* '(^|;)\\s*egg\\s*(;|$)'
        """

    # -----------------------------------------------------
    # MAXIMUM DISH PRICE
    # -----------------------------------------------------

    if max_price is not None:

        query += " AND d.price <= :max_price"

        params["max_price"] = max_price

    # -----------------------------------------------------
    # ALLERGEN FILTERING
    # -----------------------------------------------------
    # Unknown allergen information is excluded whenever
    # the user has an allergen restriction.
    # Never weaken this safety filter for fuzzy matching.

    if excluded_allergens:

        query += """
            AND d.allergens IS NOT NULL
            AND NULLIF(TRIM(d.allergens), '') IS NOT NULL
            AND NOT EXISTS (
                SELECT 1
                FROM regexp_split_to_table(
                    regexp_replace(
                        LOWER(d.allergens),
                        '[\\[\\]""{}]',
                        '',
                        'g'
                    ),
                    '[;,]'
                ) AS a
                WHERE TRIM(a) = ANY(CAST(:allergens AS text[]))
            )
        """

        params["allergens"] = [
            allergen.lower().strip()
            for allergen in excluded_allergens
        ]

    # -----------------------------------------------------
    # SPICE FILTERING
    # -----------------------------------------------------

    if spice_level is not None:

        if spice_level <= 1:

            query += """
                AND d.spice_level <= :spice_level
            """

        else:

            query += """
                AND d.spice_level >= :spice_level
            """

        params["spice_level"] = spice_level

    # -----------------------------------------------------
    # DATABASE ORDERING
    # -----------------------------------------------------

    query += """
        ORDER BY
            d.rating DESC NULLS LAST,
            r.rating DESC NULLS LAST,
            d.price ASC
    """

    # -----------------------------------------------------
    # EXECUTE SQL QUERY
    # -----------------------------------------------------

    with engine.connect() as conn:

        result = conn.execute(
            text(query),
            params
        )

        dishes = [
            dict(row)
            for row in result.mappings()
        ]

    # -----------------------------------------------------
    # LOCATION DISTANCE AND DELIVERY ETA
    # -----------------------------------------------------
    # Distances are straight-line estimates, not live road distances.
    # Calculate them whenever a location is available so nearby dish
    # recommendations can display distance even without an ETA filter.
    if max_delivery_minutes is not None and (
        origin_latitude is None or origin_longitude is None
    ):
        raise HTTPException(
            status_code=400,
            detail="A delivery location is required to estimate delivery time."
        )

    if origin_latitude is not None and origin_longitude is not None:
        eligible_dishes = []
        origin_lat = radians(float(origin_latitude))
        origin_lon = radians(float(origin_longitude))

        for dish in dishes:
            restaurant_latitude = dish.get("restaurant_latitude")
            restaurant_longitude = dish.get("restaurant_longitude")

            if restaurant_latitude is None or restaurant_longitude is None:
                continue

            lat2 = radians(float(restaurant_latitude))
            lon2 = radians(float(restaurant_longitude))
            dlat = lat2 - origin_lat
            dlon = lon2 - origin_lon

            a = (
                sin(dlat / 2) ** 2
                + cos(origin_lat) * cos(lat2) * sin(dlon / 2) ** 2
            )
            distance_km = 6371 * 2 * atan2(
                sqrt(a),
                sqrt(max(0.0, 1.0 - a))
            )

            dish["distance_km"] = round(distance_km, 2)
            travel_minutes = ceil((distance_km / 20.0) * 60)
            prep_minutes = int(dish.get("prep_minutes") or 0)
            estimated_delivery_minutes = prep_minutes + travel_minutes
            dish["estimated_travel_minutes"] = travel_minutes
            dish["estimated_delivery_minutes"] = estimated_delivery_minutes

            if (
                max_delivery_minutes is None
                or estimated_delivery_minutes <= max_delivery_minutes
            ):
                eligible_dishes.append(dish)

        dishes = eligible_dishes

        # In location-based mode, put the closest matching restaurants first.
        dishes.sort(
            key=lambda dish: (
                float(dish.get("distance_km", float("inf"))),
                -(float(dish.get("dish_rating") or 0) * 0.7
                  + float(dish.get("restaurant_rating") or 0) * 0.3)
            )
        )

    # -----------------------------------------------------
    # AVAILABILITY QUESTIONS
    # -----------------------------------------------------

    if message_type == "availability":
        dishes.sort(
            key=lambda dish: (
                diet_preference_score(dish, diet),
                float(dish.get("dish_rating") or 0),
                float(dish.get("restaurant_rating") or 0)
            ),
            reverse=True
        )
        return dishes

    # -----------------------------------------------------
    # BROAD FOOD REQUESTS
    # -----------------------------------------------------

    if not food_intent:
        # For broad requests, rank using both dish quality and restaurant
        # quality instead of relying on dish rating alone. All active hard
        # restrictions and request filters (allergens, egg, city, price,
        # spice and availability) remain applied and are never relaxed here.
        if origin_latitude is not None and origin_longitude is not None:
            dishes.sort(
                key=lambda dish: (
                    diet_preference_score(dish, diet),
                    float(dish.get("distance_km", float("inf"))),
                    -(
                        float(dish.get("dish_rating") or 0) * 0.7
                        + float(dish.get("restaurant_rating") or 0) * 0.3
                    ),
                    -float(dish.get("prep_minutes") or 9999)
                )
            )
        else:
            dishes.sort(
                key=lambda dish: (
                    diet_preference_score(dish, diet),
                    (float(dish.get("dish_rating") or 0) * 0.7)
                    + (float(dish.get("restaurant_rating") or 0) * 0.3),
                    float(dish.get("dish_rating") or 0),
                    -float(dish.get("prep_minutes") or 9999)
                ),
                reverse=True
            )
        return dishes

    # -----------------------------------------------------
    # SPELLING CORRECTION
    # -----------------------------------------------------

    corrected_intent = correct_food_intent(
        food_intent
    )

    # -----------------------------------------------------
    # FIRST: EXACT DISH MATCHING
    # -----------------------------------------------------

    exact_matches = find_exact_dishes(
        corrected_intent,
        dishes
    )

    if exact_matches:
        exact_matches = deduplicate_dishes(exact_matches)
        exact_matches.sort(
            key=lambda dish: (
                diet_preference_score(dish, diet),
                float(dish.get("dish_rating") or 0),
                float(dish.get("restaurant_rating") or 0)
            ),
            reverse=True
        )
        return exact_matches

    # -----------------------------------------------------
    # SECOND: SEMANTIC MATCHING
    # -----------------------------------------------------

    semantic_scores = search_semantic_dishes(
        corrected_intent
    )

    relevant_dishes = []

    required_tokens = set(
        normalize_text(corrected_intent).split()
    )

    for dish in dishes:

        base_name = get_base_name(
            dish["dish_name"]
        )

        name_tokens = set(
            normalize_text(base_name).split()
        )

        # Multi-word dish requests must retain every requested
        # food term. Semantic similarity alone can otherwise
        # recommend unrelated dishes (e.g. Rasmalai for biryani).
        if len(required_tokens) > 1 and not required_tokens.issubset(name_tokens):
            continue

        score = semantic_scores.get(
            base_name,
            float("-inf")
        )

        if score < MIN_SEMANTIC_SCORE:
            continue

        dish["semantic_score"] = score
        relevant_dishes.append(dish)

    # -----------------------------------------------------
    # RANK BY SEMANTIC RELEVANCE
    # -----------------------------------------------------

    if origin_latitude is not None and origin_longitude is not None:
        relevant_dishes.sort(
            key=lambda dish: (
                -float(dish["semantic_score"]),
                diet_preference_score(dish, diet),
                float(dish.get("distance_km", float("inf"))),
                -(float(dish.get("dish_rating") or 0)),
                -(float(dish.get("restaurant_rating") or 0))
            )
        )
    else:
        relevant_dishes.sort(
            key=lambda dish: (
                dish["semantic_score"],
                diet_preference_score(dish, diet),
                dish["dish_rating"] or 0,
                dish["restaurant_rating"] or 0
            ),
            reverse=True
        )

    return deduplicate_dishes(relevant_dishes)
