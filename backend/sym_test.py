
import json
import faiss
from pathlib import Path
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent.parent

# Load existing FAISS index
index = faiss.read_index(
    str(BASE_DIR / "semantic_food.index")
)

# Load corresponding dish names
with open(
    BASE_DIR / "semantic_food_names.json",
    encoding="utf-8"
) as f:
    dish_names = json.load(f)

# Load semantic profiles
with open(
    BASE_DIR / "semantic_profiles.json",
    encoding="utf-8"
) as f:
    profiles = json.load(f)

# Verify semantic profile coverage
names = [p["dish_name"] for p in profiles]





# Load embedding model
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)

# Test natural-language food request
query ="soft and fluffy"

query_embedding = model.encode(
    [query],
    convert_to_numpy=True,
    normalize_embeddings=True
)

scores, indices = index.search(
    query_embedding,
    index.ntotal
)

# Group serving variants under their base dish
VARIANTS = {"Regular", "Large", "Combo", "Special"}

matches = {}

for score, idx in zip(scores[0], indices[0]):

    if idx < 0:
        continue

    name = dish_names[idx]
    parts = name.rsplit(" (", 1)

    if len(parts) == 2 and parts[1].endswith(")"):
        variant = parts[1][:-1]

        if variant in VARIANTS:
            base_name = parts[0]
        else:
            base_name = name
    else:
        base_name = name

    if (
        base_name not in matches
        or float(score) > matches[base_name]
    ):
        matches[base_name] = float(score)

# Show top 10 distinct dishes
print("\n--- TOP 10 DISTINCT DISHES ---")

for name, score in sorted(
    matches.items(),
    key=lambda item: item[1],
    reverse=True
)[:10]:
    print(name, round(score, 4))
    