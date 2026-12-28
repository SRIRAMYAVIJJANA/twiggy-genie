"""Shared hard-safety checks for cart and order operations.

Diet labels are preferences, except a saved Jain profile, which is treated as
an explicit standing restriction. Declared allergens are always hard
restrictions; missing allergen metadata fails closed when restrictions exist.
"""

import json
import re

from normalization import ALLERGEN_ALIASES


def normalize_values(value):
    """Normalize JSON, list, comma-separated, or semicolon-separated values."""
    if value is None:
        return set()
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            value = parsed if isinstance(parsed, list) else [value]
        except (json.JSONDecodeError, TypeError):
            value = re.split(r"[;,]", value)
    if not isinstance(value, (list, tuple, set)):
        value = [value]
    normalized = set()
    for item in value:
        if item is None:
            continue
        token = str(item).strip().lower()
        if token:
            normalized.add(ALLERGEN_ALIASES.get(token, token))
    return normalized


def validate_dish_constraints(dish, claims):
    """Return a safety error, or None when the dish is permitted."""
    claims = claims or {}
    diet = str(claims.get("diet") or "").strip().lower()
    veg_type = str(dish.get("veg_type") or "").strip().lower()

    # Jain is the only diet profile treated as a standing hard restriction.
    # Vegetarian/eggetarian/non-vegetarian labels remain preferences.
    if diet == "jain":
        if veg_type not in {"veg", "vegetarian"} or dish.get("jain_friendly") is not True:
            return "This dish does not meet your Jain dietary restriction."

    user_allergens = normalize_values(claims.get("allergens"))
    if user_allergens:
        dish_allergens = normalize_values(dish.get("allergens"))
        if not dish_allergens:
            return ("Unable to verify this dish allergen information. "
                    "It cannot be added while you have allergen restrictions.")
        conflicts = user_allergens.intersection(dish_allergens)
        if conflicts:
            return {
                "message": "This dish contains allergens in your restricted list.",
                "conflicting_allergens": sorted(conflicts)
            }
    return None
