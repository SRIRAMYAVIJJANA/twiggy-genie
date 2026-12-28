"""Conservative offline spell correction for food and city terms."""
import re
from difflib import get_close_matches

PROTECTED = {
    "no", "not", "never", "without", "avoid", "exclude", "allergy", "allergic",
    "allergen", "allergens", "veg", "vegetarian", "nonveg", "non", "jain",
    "egg", "eggs", "eggetarian", "peanut", "peanuts", "nuts", "dairy", "milk",
    "gluten", "wheat", "soy", "soya", "shellfish", "prawns", "shrimp",
    "under", "below", "less", "than", "budget", "rupees", "rs",
    "allergies", "intolerance", "intolerant", "almond", "almonds",
    "cashew", "cashews", "walnut", "walnuts", "pistachio", "pistachios",
    "groundnut", "groundnuts", "crab", "crabs", "lobster", "lobsters",
    "one", "two", "three", "four", "five", "six", "seven", "eight",
    "nine", "ten", "first", "second", "third", "another", "same",
    "address", "phone", "order", "ordered", "quantity", "total"
}
VOCABULARY = {
    "biryani", "pizza", "burger", "dosa", "idli", "vada", "samosa", "paneer",
    "chicken", "mutton", "fish", "prawns", "noodles", "pasta", "sandwich",
    "fries", "paratha", "chapati", "roti", "thali", "rice", "dessert",
    "desserts", "sweet", "sweets", "icecream", "kulfi", "gulabjamun",
    "rasmalai", "brownie", "cake", "pastry", "chocolate", "cheesecake",
    "salad", "soup", "shawarma", "tandoori", "kebab", "momos", "manchurian",
    "spicy", "mild", "bengaluru", "bangalore", "hyderabad", "chennai",
    "mumbai", "delhi", "pune", "crispy", "cheesy", "hungry", "craving"
}
ALIASES = {
    "banglore": "Bangalore",
    "bangaluru": "Bengaluru",
    "hydrabad": "Hyderabad",
    "hyderbad": "Hyderabad",
    "biriyani": "biryani",
    "lucnch": "lunch",
    "gulabjamun": "gulab jamun"
}


def correct_food_spelling(message: str, allow_fuzzy: bool = True):
    original = message or ""
    corrected = original
    changes = []

    for wrong, right in ALIASES.items():
        pattern = re.compile(r"(?<!\w)" + re.escape(wrong) + r"(?!\w)", re.IGNORECASE)
        corrected, count = pattern.subn(right, corrected)
        if count:
            changes.append({"from": wrong, "to": right})

    if not allow_fuzzy:
        return corrected, changes

    def replace_word(match):
        word = match.group(0)
        lowered = word.lower()
        if lowered in PROTECTED or lowered in VOCABULARY or len(lowered) < 5:
            return word
        candidates = get_close_matches(lowered, VOCABULARY, n=1, cutoff=0.86)
        if not candidates:
            return word
        replacement = candidates[0]
        if word.isupper():
            replacement = replacement.upper()
        elif word[0].isupper():
            replacement = replacement.capitalize()
        changes.append({"from": word, "to": replacement})
        return replacement

    corrected = re.sub(r"\b[A-Za-z]+\b", replace_word, corrected)
    return corrected, changes
