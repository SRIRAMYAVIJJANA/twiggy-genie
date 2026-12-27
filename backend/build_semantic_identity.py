
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = BASE_DIR / "structured_semantic_profiles.json"
OUTPUT_FILE = BASE_DIR / "semantic_identity_profiles.json"


def clean_attributes(values):
    """Normalize and remove duplicate attribute values."""
    if not isinstance(values, list):
        return []

    cleaned = []

    for value in values:
        if not isinstance(value, str):
            continue

        value = value.strip().lower()

        if value and value not in cleaned:
            cleaned.append(value)

    return cleaned


def build_semantic_identity(profile):
    dish_name = profile.get("dish_name", "").strip()

    if not dish_name:
        return None

    # Support both the current and earlier profile field names.
    tastes = clean_attributes(
        profile.get("taste_mentions")
        or profile.get("dominant_taste", [])
    )

    secondary_tastes = clean_attributes(
        profile.get("secondary_tastes", [])
    )

    textures = clean_attributes(
        profile.get("texture")
        or profile.get("texture_mentions", [])
    )

    # Preserve the distinction without duplicating taste terms.
    for taste in secondary_tastes:
        if taste not in tastes:
            tastes.append(taste)

    parts = [dish_name + "."]

    if tastes:
        parts.append(
            "Taste: " + ", ".join(tastes) + "."
        )

    if textures:
        parts.append(
            "Texture: " + ", ".join(textures) + "."
        )

    if tastes and textures:
        experience = (
            f"Overall eating experience: "
            f"{', '.join(tastes)} flavors with "
            f"{', '.join(textures)} textures."
        )
    elif tastes:
        experience = (
            f"Overall eating experience: "
            f"a dish characterized by {', '.join(tastes)} flavors."
        )
    elif textures:
        experience = (
            f"Overall eating experience: "
            f"a dish characterized by {', '.join(textures)} textures."
        )
    else:
        experience = None

    if experience:
        parts.append(experience)

    return {
        "dish_name": dish_name,
        "taste": tastes,
        "texture": textures,
        "semantic_identity": " ".join(parts),
        "needs_review": not tastes or not textures
    }


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        profiles = json.load(file)

    if not isinstance(profiles, list):
        raise ValueError("Expected a JSON list of dish profiles.")

    identities = []
    seen = set()

    for profile in profiles:
        identity = build_semantic_identity(profile)

        if identity is None:
            continue

        name = identity["dish_name"]

        if name in seen:
            continue

        seen.add(name)
        identities.append(identity)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            identities,
            file,
            indent=2,
            ensure_ascii=False
        )

    review = [
        item["dish_name"]
        for item in identities
        if item["needs_review"]
    ]

    print("Semantic identity generation complete.")
    print(f"Profiles processed: {len(identities)}")
    print(f"Profiles needing review: {len(review)}")
    print(f"Output: {OUTPUT_FILE}")

    if review:
        print("\nProfiles needing review:")
        for name in review:
            print("-", name)


if __name__ == "__main__":
    main()
