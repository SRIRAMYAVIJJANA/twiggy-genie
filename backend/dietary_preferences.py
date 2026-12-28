"""Soft ranking preferences for dish dietary labels.

Diet labels influence recommendation order but do not remove otherwise valid
dishes. Jain standing restrictions and allergen exclusions remain hard filters.
"""


def diet_preference_score(dish, diet):
    """Return a small preference score; never use this as a safety decision."""
    preference = str(diet or "").strip().lower().replace("-", "").replace(" ", "")
    veg_type = str((dish or {}).get("veg_type") or "").strip().lower()
    veg_type = veg_type.replace("-", "").replace("_", "").replace(" ", "")

    if veg_type in {"vegetarian", "veg"}:
        veg_type = "veg"
    elif veg_type in {"nonvegetarian", "nonveg", "meat"}:
        veg_type = "nonveg"
    elif veg_type in {"eggetarian", "egg"}:
        veg_type = "egg"

    if preference in {"veg", "vegetarian", "pureveg"}:
        return {"veg": 2, "egg": 1, "nonveg": 0}.get(veg_type, 0)
    if preference in {"eggetarian", "eggitarian"}:
        return {"veg": 2, "egg": 2, "nonveg": 0}.get(veg_type, 0)
    if preference in {"nonveg", "nonvegetarian"}:
        return {"nonveg": 2, "egg": 1, "veg": 0}.get(veg_type, 0)
    return 0
