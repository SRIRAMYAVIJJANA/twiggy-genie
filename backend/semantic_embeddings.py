
import json
import numpy as np
import pandas as pd
import faiss

from pathlib import Path
from sentence_transformers import SentenceTransformer


BASE_DIR = Path(__file__).resolve().parent.parent

# Load original dish data
dishes = pd.read_csv(BASE_DIR / "dishes.csv")

dish_names = (
    dishes["name"]
    .dropna()
    .drop_duplicates()
    .tolist()
)

# Serving variants
VARIANTS = {"Regular", "Large", "Combo", "Special"}


def get_base_name(name):
    parts = name.rsplit(" (", 1)

    if len(parts) == 2 and parts[1].endswith(")"):
        variant = parts[1][:-1]

        if variant in VARIANTS:
            return parts[0]

    return name


# Load semantic profiles
with open(
    BASE_DIR / "semantic_profiles.json",
    encoding="utf-8"
) as f:
    profiles = json.load(f)

profile_lookup = {
    p["dish_name"]: p["semantic_description"]
    for p in profiles
    if p.get("dish_name") and p.get("semantic_description")
}

# Create semantic text for all original dish entries
texts = []
indexed_dish_names = []
missing = []

for name in dish_names:
    base_name = get_base_name(name)
    description = profile_lookup.get(base_name)

    if not description:
        missing.append(name)
        continue

    texts.append(name + ". " + description)
    indexed_dish_names.append(name)

if missing:
    raise ValueError(
        f"Missing semantic descriptions for: {missing}"
    )

# Load embedding model locally
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)

# Generate normalized embeddings
embeddings = model.encode(
    texts,
    convert_to_numpy=True,
    normalize_embeddings=True,
    show_progress_bar=True
)

embeddings = np.ascontiguousarray(
    embeddings,
    dtype=np.float32
)

# Build FAISS index
index = faiss.IndexFlatIP(embeddings.shape[1])
index.add(embeddings)

# Save index
faiss.write_index(
    index,
    str(BASE_DIR / "semantic_food.index")
)

# Save corresponding original dish names
with open(
    BASE_DIR / "semantic_food_names.json",
    "w",
    encoding="utf-8"
) as f:
    json.dump(
        indexed_dish_names,
        f,
        indent=2,
        ensure_ascii=False
    )


