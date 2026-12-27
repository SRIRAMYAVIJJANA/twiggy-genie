
import re

from sqlalchemy import text
from database import engine
from fastapi import HTTPException

from semantic_search import (
    search_semantic_dishes,
    get_base_name,
    normalize_text,
    get_query_tokens
)


# Used only for broader semantic requests without exact dish-name matches.
MIN_SEMANTIC_SCORE = 0.30


def find_exact_dishes(food_intent, dishes):
    """
    Find direct dish-name matches before semantic matching.

    Examples:
        biryani -> dishes containing biryani
        chicken biryani -> dishes containing both words
        paneer -> dishes containing paneer
    """
    query_tokens = get_query_tokens(food_intent)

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
    message_type="food_request"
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
            r.cuisine
        FROM dishes d
        JOIN restaurants r
            ON d.restaurant_id = r.id
        WHERE 1=1
    """

    params = {}

    # Only recommend from open restaurants.
    if open_only:
        query += " AND r.is_open = TRUE"

    # Restaurant or city filtering.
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

    # Cuisine.
    if cuisine:

        query += """
            AND LOWER(r.cuisine) = LOWER(:cuisine)
        """

        params["cuisine"] = cuisine

    # Dietary filtering.
    if diet == "veg":

        query += " AND d.veg_type = 'veg'"

    elif diet == "egg":

        query += " AND d.veg_type IN ('veg', 'egg')"

    elif diet == "nonveg":

        query += " AND d.veg_type = 'nonveg'"

    # Jain preference.
    if jain_friendly:
        query += " AND d.jain_friendly = TRUE"

    # Egg restriction.
    if not egg_allowed:

        query += """
            AND d.veg_type != 'egg'
            AND COALESCE(d.allergens, '')
                !~* '(^|;)\\s*egg\\s*(;|$)'
        """

    # Maximum price.
    if max_price is not None:

        query += " AND d.price <= :max_price"

        params["max_price"] = max_price

    # Allergen filtering.
    # Unknown allergen information is excluded when a restriction exists.
    if excluded_allergens:

        query += """
            AND d.allergens IS NOT NULL
            AND NULLIF(TRIM(d.allergens), '') IS NOT NULL
            AND NOT EXISTS (
                SELECT 1
                FROM unnest(
                    string_to_array(LOWER(d.allergens), ';')
                ) AS a
                WHERE TRIM(a) = ANY(CAST(:allergens AS text[]))
            )
        """

        params["allergens"] = [
            allergen.lower().strip()
            for allergen in excluded_allergens
        ]

    # Spice filtering.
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

    # Database ordering.
    query += """
        ORDER BY
            d.rating DESC NULLS LAST,
            r.rating DESC NULLS LAST,
            d.price ASC
    """

    # Execute query.
    with engine.connect() as conn:

        result = conn.execute(
            text(query),
            params
        )

        dishes = [
            dict(row)
            for row in result.mappings()
        ]

    # Availability questions do not require semantic matching.
    if message_type == "availability":
        return dishes

    # Broad requests return all SQL-filtered dishes.
    if not food_intent:
        return dishes

    # First: direct dish-name matching.
    exact_matches = find_exact_dishes(
        food_intent,
        dishes
    )

    if exact_matches:
        return deduplicate_dishes(exact_matches)

    # Second: semantic matching for broader concepts.
    semantic_scores = search_semantic_dishes(
        food_intent
    )

    relevant_dishes = []

    for dish in dishes:

        base_name = get_base_name(
            dish["dish_name"]
        )

        score = semantic_scores.get(
            base_name,
            float("-inf")
        )

        if score < MIN_SEMANTIC_SCORE:
            continue

        dish["semantic_score"] = score
        relevant_dishes.append(dish)

    # Rank by semantic relevance first.
    relevant_dishes.sort(
        key=lambda dish: (
            dish["semantic_score"],
            dish["dish_rating"] or 0,
            dish["restaurant_rating"] or 0
        ),
        reverse=True
    )

    return deduplicate_dishes(relevant_dishes)
