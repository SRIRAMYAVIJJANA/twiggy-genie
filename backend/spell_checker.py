"""Conservative offline spelling correction grounded in the actual menu vocabulary."""
import json
import re
from difflib import get_close_matches
from pathlib import Path

PROTECTED = {
    "no", "not", "never", "without", "avoid", "exclude", "dont", "don't",
    "allergy", "allergic", "allergen", "allergens", "veg", "vegetarian",
    "nonveg", "non", "jain", "egg", "eggs", "eggetarian", "peanut",
    "peanuts", "nuts", "dairy", "milk", "gluten", "wheat", "soy", "soya",
    "shellfish", "prawns", "shrimp", "under", "below", "less", "than",
    "budget", "rupees", "rs", "allergies", "intolerance", "intolerant",
    "almond", "almonds", "cashew", "cashews", "walnut", "walnuts",
    "pistachio", "pistachios", "groundnut", "groundnuts", "crab", "crabs",
    "lobster", "lobsters", "one", "two", "three", "four", "five", "six",
    "seven", "eight", "nine", "ten", "first", "second", "third", "another",
    "same", "address", "phone", "order", "ordered", "quantity", "total"
}

BASE_FOOD_VOCABULARY = {
    "biryani", "pizza", "burger", "dosa", "idli", "vada", "samosa", "paneer",
    "chicken", "mutton", "fish", "prawns", "noodles", "pasta", "sandwich",
    "fries", "paratha", "chapati", "roti", "thali", "rice", "dessert",
    "desserts", "sweet", "sweets", "icecream", "kulfi", "gulabjamun",
    "rasmalai", "brownie", "cake", "pastry", "chocolate", "cheesecake",
    "salad", "soup", "shawarma", "tandoori", "kebab", "momos", "manchurian",
    "spicy", "mild", "crispy", "cheesy"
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

VARIANT_SUFFIX = re.compile(r"\s+\((?:regular|large|combo|special)\)$", re.IGNORECASE)


def _load_menu_vocabulary():
    """Load dish tokens from the same menu-name asset used by semantic search."""
    vocabulary = set()
    menu_path = Path(__file__).resolve().parent.parent / "semantic_food_names.json"
    try:
        names = json.loads(menu_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError):
        return vocabulary

    if not isinstance(names, list):
        return vocabulary

    for name in names:
        if not isinstance(name, str):
            continue
        base_name = VARIANT_SUFFIX.sub("", name.strip())
        vocabulary.update(
            token.lower()
            for token in re.findall(r"[A-Za-z]+", base_name)
            if len(token) >= 4
        )
    return vocabulary


MENU_VOCABULARY = _load_menu_vocabulary()
FOOD_VOCABULARY = BASE_FOOD_VOCABULARY | MENU_VOCABULARY
VOCABULARY = FOOD_VOCABULARY | {
    "bengaluru", "bangalore", "hyderabad", "chennai", "mumbai", "delhi",
    "pune", "hungry", "craving", "lunch", "breakfast", "dinner", "snack"
}


def is_food_term(word: str) -> bool:
    """Return whether a corrected token is present in known food vocabulary."""
    return (word or "").lower().strip() in FOOD_VOCABULARY


def _match_case(original, replacement):
    if original.isupper():
        return replacement.upper()
    if original[:1].isupper():
        return replacement.capitalize()
    return replacement


def correct_food_spelling(message: str, allow_fuzzy: bool = True):
    """Correct high-confidence word typos without changing protected terms."""
    original = message or ""
    corrected = original
    changes = []

    for wrong, right in ALIASES.items():
        pattern = re.compile(r"(?<!\w)" + re.escape(wrong) + r"(?!\w)", re.IGNORECASE)
        corrected, count = pattern.subn(
            lambda match: _match_case(match.group(0), right),
            corrected
        )
        if count:
            changes.append({"from": wrong, "to": right})

    if not allow_fuzzy:
        return corrected, changes

    def replace_word(match):
        word = match.group(0)
        lowered = word.lower()
        if lowered in PROTECTED or lowered in VOCABULARY or len(lowered) < 4:
            return word

        candidates = get_close_matches(
            lowered,
            sorted(VOCABULARY),
            n=1,
            cutoff=0.84
        )
        if not candidates:
            return word

        replacement = _match_case(word, candidates[0])
        changes.append({"from": word, "to": replacement})
        return replacement

    corrected = re.sub(r"\b[A-Za-z]+\b", replace_word, corrected)
    return corrected, changes
