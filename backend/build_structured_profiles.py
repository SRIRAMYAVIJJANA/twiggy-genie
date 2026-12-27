
import json
import re
import unicodedata

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = BASE_DIR / "semantic_profiles.json"
OUTPUT_FILE = BASE_DIR / "structured_semantic_profiles.json"


TASTE_TERMS = {
    "sweet", "sour", "tangy", "spicy", "hot",
    "savory", "bitter", "salty", "floral",
    "peppery", "nutty", "smoky", "aromatic",
    "earthy", "mild", "rich", "fragrant",
    "buttery", "zesty", "creamy", "milky",
    "fermented", "tart"
}

TEXTURE_TERMS = {
    "crispy", "crunchy", "soft", "fluffy",
    "smooth", "chewy", "tender", "juicy",
    "spongy", "silky", "grainy", "airy",
    "moist", "dense", "crisp", "crusty",
    "creamy", "velvety", "light", "thick"
}

PREPARATION_TERMS = {
    "deep-fried", "shallow-fried", "pan-fried",
    "stir-fried", "wok-fried", "fried",
    "grilled", "steamed", "baked", "roasted",
    "boiled", "simmered", "sauteed",
    "slow-cooked", "dum-cooked", "dum",
    "toasted", "braised", "marinated"
}

OCCASION_TERMS = {
    "breakfast", "lunch", "dinner",
    "dessert", "snack", "appetizer",
    "starter", "main course", "side dish"
}


def normalize_text(text):

    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u2011", "-")
    text = text.replace("\u2013", "-")
    text = text.replace("\u2014", "-")
    text = text.replace("\u00a0", " ")

    return re.sub(r"\s+", " ", text.lower()).strip()


def find_terms(text, terms):

    found = []

    for term in terms:

        pattern = (
            r"(?<![a-z])"
            + re.escape(term)
            + r"(?![a-z])"
        )

        if re.search(pattern, text):
            found.append(term)

    return sorted(set(found))


def clean_phrase(phrase):

    phrase = phrase.strip(" ,.;:-")

    phrase = re.sub(
        r"\s+",
        " ",
        phrase
    )

    return phrase


def extract_ingredients(text):

    patterns = [
        r"(?:made from|made with|prepared with|cooked with|"
        r"filled with|tossed with|combined with|"
        r"featuring|containing|flavored with|"
        r"seasoned with|enriched with)\s+"
        r"([^.;]+)",

        r"(?:of|with)\s+"
        r"((?:[\w-]+\s*){1,12})"
        r"(?:;|, delivering|, offering|, providing|\.)"
    ]

    ingredients = []

    for pattern in patterns:

        matches = re.findall(pattern, text)

        for match in matches:

            phrase = clean_phrase(match)

            if phrase and len(phrase.split()) <= 15:
                ingredients.append(phrase)

    return list(dict.fromkeys(ingredients))


def extract_preparation(text):

    patterns = [
        r"prepared by ([^.;]+)",
        r"made by ([^.;]+)",
        r"cooked by ([^.;]+)",
        r"cooked using ([^.;]+)",
        r"prepared using ([^.;]+)"
    ]

    methods = find_terms(text, PREPARATION_TERMS)

    for pattern in patterns:

        matches = re.findall(pattern, text)

        for match in matches:
            methods.extend(
                find_terms(match, PREPARATION_TERMS)
            )

    return sorted(set(methods))


def extract_attributes(description):

    text = normalize_text(description)

    return {
        "taste_mentions": find_terms(
            text,
            TASTE_TERMS
        ),

        "texture": find_terms(
            text,
            TEXTURE_TERMS
        ),

        "ingredients": extract_ingredients(text),

        "meal_occasion": find_terms(
            text,
            OCCASION_TERMS
        ),

        "preparation": extract_preparation(text)
    }


def build_profiles():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    with open(INPUT_FILE, encoding="utf-8") as f:
        profiles = json.load(f)

    structured_profiles = []

    for profile in profiles:

        dish_name = profile.get("dish_name")
        description = profile.get("semantic_description")

        if not dish_name or not description:
            print("Skipping incomplete profile:", dish_name)
            continue

        attributes = extract_attributes(description)

        structured_profiles.append({
            "dish_name": dish_name,
            "semantic_description": description,
            **attributes
        })

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(
            structured_profiles,
            f,
            indent=2,
            ensure_ascii=False
        )

    print("\nStructured profile generation completed.")
    print(f"Input profiles: {len(profiles)}")
    print(f"Output profiles: {len(structured_profiles)}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    build_profiles()
