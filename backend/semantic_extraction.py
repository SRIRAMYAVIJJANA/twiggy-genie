
import pandas as pd
from pathlib import Path
from agent.llm import client
import json
import time

BASE_DIR = Path(__file__).resolve().parent.parent

DISHES_PATH = BASE_DIR / "dishes.csv"
OUTPUT_PATH = BASE_DIR / "semantic_profiles.json"

dishes = pd.read_csv(DISHES_PATH)

dish_names = (
    dishes["name"]
    .dropna()
    .drop_duplicates()
    .tolist()
)

# Only these suffixes represent serving variants
VARIANTS = {"Regular", "Large", "Combo", "Special"}


def get_base_name(name):
    parts = name.rsplit(" (", 1)

    if len(parts) == 2 and parts[1].endswith(")"):
        variant = parts[1][:-1]

        if variant in VARIANTS:
            return parts[0]

    return name


# Get unique base dishes
base_dishes = list(dict.fromkeys(
    get_base_name(name) for name in dish_names
))



def generate_semantic_profiles(base_dishes):

    if OUTPUT_PATH.exists():
        with open(OUTPUT_PATH, "r", encoding="utf-8") as file:
            old_profiles = json.load(file)
    else:
        old_profiles = []

    # Preserve existing descriptions and associate them with base dishes
    profile_lookup = {}

    for p in old_profiles:
        name = p.get("dish_name")
        description = p.get("semantic_description")

        if name and description:
            base_name = get_base_name(name)

            if base_name not in profile_lookup:
                profile_lookup[base_name] = description

    profiles = [
        {
            "dish_name": name,
            "semantic_description": description
        }
        for name, description in profile_lookup.items()
    ]

    completed = set(profile_lookup)

    remaining = [
        name for name in base_dishes
        if name not in completed
    ]


    batch_size = 5

    for start in range(0, len(remaining), batch_size):

        batch = remaining[start:start + batch_size]

        prompt = f"""
You are creating semantic food descriptions for a food discovery system.

For each food name, write one concise, informative description covering:

- What the dish generally is
- Its typical taste and flavour profile
- Its typical texture
- Its common preparation or cooking style
- The kind of eating experience it offers

Use general food knowledge.

Be accurate and conservative.
If a detail is uncertain, omit it or say unknown.
Do not invent specific ingredients, allergens, dietary properties,
or restaurant-specific information.

Return valid JSON in this format:

{{
  "profiles": [
    {{
      "dish_name": "exact food name",
      "semantic_description": "description"
    }}
  ]
}}

Food names:
{json.dumps(batch, ensure_ascii=False)}
"""

        try:
            response = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )

            result = json.loads(
                response.choices[0].message.content
            )

            new_profiles = result.get("profiles", [])

            valid_profiles = [
                p for p in new_profiles
                if p.get("dish_name") in batch
                and p.get("semantic_description")
                and p["dish_name"] not in completed
            ]

            for p in valid_profiles:
                profiles.append({
                    "dish_name": p["dish_name"],
                    "semantic_description": p["semantic_description"]
                })

                completed.add(p["dish_name"])

            # Save after every successful batch
            with open(
                OUTPUT_PATH, "w", encoding="utf-8"
            ) as file:
                json.dump(
                    profiles,
                    file,
                    indent=2,
                    ensure_ascii=False
                )

            print(
                f"Processed: {len(completed)}/{len(base_dishes)}"
            )

            # Avoid unnecessary delay after the final batch
            if start + batch_size < len(remaining):
                time.sleep(10)

        except Exception as e:
            print("Batch failed:", e)
            print("Progress saved. Rerun to process remaining dishes.")
            break

    missing = set(base_dishes) - completed



    
    return profiles


semantic_profiles = generate_semantic_profiles(base_dishes)
