import re
from difflib import get_close_matches

CITIES = [
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune"
]

CITY_ALIASES = {
    "hyd": "Hyderabad",
    "hydrabad": "Hyderabad",
    "bangalore": "Bengaluru",
    "banglore": "Bengaluru",
    "blr": "Bengaluru",
    "mum": "Mumbai",
    "bombay": "Mumbai"
}


def normalize_city(city):
    if not city:
        return None

    city = city.strip().lower()

    if city in CITY_ALIASES:
        return CITY_ALIASES[city]

    for known_city in CITIES:
        if city == known_city.lower():
            return known_city

    matches = get_close_matches(
    city, [c.lower() for c in CITIES], n=1, cutoff=0.8
) if len(city) >= 5 else []

    if matches:
        return next(
            c for c in CITIES
            if c.lower() == matches[0]
        )

    return None
ALLERGEN_ALIASES = {
    "milk": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "lactose": "dairy",

    "nuts": "tree_nut",
    "tree nuts": "tree_nut",
    "almond": "tree_nut",
    "cashew": "tree_nut",
    "walnut": "tree_nut",
    "pistachio": "tree_nut",

    "groundnut": "peanut",
    "ground nuts": "peanut",
    "peanuts":"peanut",

    "prawn": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",

    "wheat": "gluten",
    "bread": "gluten",

    "soya": "soy",
    "soybean": "soy",
}
VALID_ALLERGENS = {
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut"
}


def normalize_allergens(allergens):
    if not allergens:
        return []

    normalized = []

    for allergen in allergens:
        allergen = allergen.strip().lower()
        allergen = ALLERGEN_ALIASES.get(allergen, allergen)

        if allergen not in VALID_ALLERGENS:
            raise ValueError(f"Unknown allergen: {allergen}")

        if allergen not in normalized:
            normalized.append(allergen)

    return normalized
DIET_ALIASES = {
    "veg": "veg",
    "vegetarian": "veg",
    "veggie": "veg",

    "non veg": "nonveg",
    "non-veg": "nonveg",
    "nonvegetarian": "nonveg",
    "non-vegetarian": "nonveg",
    "nonveg": "nonveg",

    "egg": "egg",
    "eggetarian": "egg",
    "vegetarian with egg": "egg"
}

def normalize_diet(diet):
    if not diet:
        return None

    diet = diet.strip().lower()

    if diet not in DIET_ALIASES:
        raise ValueError(f"Unknown diet preference: {diet}")

    return DIET_ALIASES[diet]
SPICE_ALIASES = {
    "no spice": 0,
    "not spicy": 0,
    "mild": 1,
    "less spicy": 1,
    "medium": 3,
    "moderate": 3,
    "spicy": 4,
    "hot": 4,
    "very spicy": 5,
    "extra spicy": 5
}


def normalize_spice(spice):
    if spice is None:
        return None

    if isinstance(spice, int):
        if 0 <= spice <= 5:
            return spice
        raise ValueError("Spice level must be between 0 and 5")

    spice = str(spice).strip().lower()

    if spice.isdigit():
        return normalize_spice(int(spice))

    if spice not in SPICE_ALIASES:
        raise ValueError(f"Unknown spice preference: {spice}")

    return SPICE_ALIASES[spice]
def normalize_price(price):
    if price is None:
        return None

    if isinstance(price, (int, float)):
        if price < 0:
            raise ValueError("Price cannot be negative")
        return float(price)

    price = str(price).strip().lower()
    price = price.replace("₹", "").replace("rs.", "").replace("rs", "")
    price = re.sub(r"(under|below|less than|budget|max|maximum)", "", price)
    price = price.strip()

    try:
        value = float(price)
    except ValueError:
        raise ValueError(f"Invalid price: {price}")

    if value < 0:
        raise ValueError("Price cannot be negative")

    return value
CUISINE_ALIASES = {
    "biryani": "Biryani",

    "chinese": "Chinese",
    "indo chinese": "Chinese",
    "indo-chinese": "Chinese",

    "dessert": "Desserts",
    "desserts": "Desserts",
    "sweet": "Desserts",
    "sweets": "Desserts",

    "healthy": "Healthy",
    "health food": "Healthy",

    "north indian": "North Indian",
    "north-indian": "North Indian",
    "north indian food": "North Indian",

    "seafood": "Seafood",
    "sea food": "Seafood",

    "south indian": "South Indian",
    "south-indian": "South Indian",
    "south indian food": "South Indian",

    "street food": "Street Food",
    "streetfood": "Street Food"
}


def normalize_cuisine(cuisine):
    if not cuisine:
        return None

    cuisine = cuisine.strip().lower()

    if cuisine not in CUISINE_ALIASES:
        raise ValueError(f"Unknown cuisine: {cuisine}")

    return CUISINE_ALIASES[cuisine]