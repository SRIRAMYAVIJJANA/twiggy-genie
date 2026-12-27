
import json
import re
import numpy as np
import faiss

from pathlib import Path
from sentence_transformers import SentenceTransformer


BASE_DIR = Path(__file__).resolve().parent.parent

# Preserve and load the existing local FAISS index.
index = faiss.read_index(
    str(BASE_DIR / "semantic_food.index")
)

with open(
    BASE_DIR / "semantic_food_names.json",
    encoding="utf-8"
) as f:
    dish_names = json.load(f)

with open(
    BASE_DIR / "semantic_profiles.json",
    encoding="utf-8"
) as f:
    profiles = json.load(f)


VARIANTS = {"Regular", "Large", "Combo", "Special"}


def get_base_name(name):
    parts = name.rsplit(" (", 1)

    if len(parts) == 2 and parts[1].endswith(")"):
        if parts[1][:-1] in VARIANTS:
            return parts[0].strip()

    return name.strip()


def normalize_text(value):
    value = str(value or "").lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def tokenize(value):
    return set(normalize_text(value).split())


# Normalize profile names so variant names do not break lookup.
profile_lookup = {}

for profile in profiles:
    name = profile.get("dish_name")
    description = profile.get("semantic_description")

    if name and description:
        base_name = get_base_name(name)
        profile_lookup[normalize_text(base_name)] = description


# Keep the existing local embedding model.
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)


STOP_WORDS = {
    "a", "an", "the", "i", "m", "am", "my", "me",
    "want", "need", "some", "something", "anything",
    "please", "food", "dish", "dishes", "meal", "meals",
    "for", "give", "show", "find", "recommend", "suggest",
    "like", "any", "and", "with", "in", "at", "to",
    "of", "it", "this", "that", "there", "good",
    "craving", "crave", "hungry", "maybe", "actually"
}


def get_query_tokens(food_intent):
    return tokenize(food_intent) - STOP_WORDS


def convert_faiss_score(score):
    """
    Convert FAISS scores into a cosine-like similarity.

    Inner product:
        Normalized vectors already produce cosine similarity.

    Squared L2:
        For normalized vectors, cosine similarity = 1 - distance / 2.
    """
    score = float(score)

    if index.metric_type == faiss.METRIC_L2:
        return 1.0 - (score / 2.0)

    return score


def search_semantic_dishes(food_intent):

    if not food_intent or not dish_names:
        return {}

    query_embedding = model.encode(
        [food_intent],
        convert_to_numpy=True,
        normalize_embeddings=True
    ).astype(np.float32)

    if query_embedding.shape[1] != index.d:
        raise ValueError(
            "Semantic embedding dimension does not match the FAISS index."
        )

    scores, indices = index.search(
        query_embedding,
        index.ntotal
    )

    query_tokens = get_query_tokens(food_intent)

    semantic_scores = {}

    for raw_score, idx in zip(scores[0], indices[0]):

        if idx < 0 or idx >= len(dish_names):
            continue

        dish_name = dish_names[idx]
        base_name = get_base_name(dish_name)

        normalized_name = normalize_text(base_name)

        name_tokens = tokenize(base_name)

        description = profile_lookup.get(
            normalized_name,
            ""
        )

        description_tokens = tokenize(description)

        semantic_score = convert_faiss_score(raw_score)

        keyword_score = 0.0

        if query_tokens:

            matched_tokens = sum(
                1.0 if token in name_tokens
                else 0.4 if token in description_tokens
                else 0.0
                for token in query_tokens
            )

            keyword_score = matched_tokens / len(query_tokens)

        final_score = (
            0.65 * semantic_score
            + 0.35 * keyword_score
        )

        semantic_scores[base_name] = max(
            semantic_scores.get(base_name, float("-inf")),
            final_score
        )

    return semantic_scores
