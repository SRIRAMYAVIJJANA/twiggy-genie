
import json
import re
from difflib import SequenceMatcher, get_close_matches
from functools import lru_cache
from pathlib import Path

import faiss
import numpy as np

from semantic_onnx import ONNXSentenceEncoder


# =========================================================
# LOAD EXISTING FAISS INDEX AND DATA
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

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


# =========================================================
# DISH NAME HELPERS
# =========================================================

VARIANTS = {
    "Regular",
    "Large",
    "Combo",
    "Special"
}


def get_base_name(name):

    parts = name.rsplit(" (", 1)

    if len(parts) == 2 and parts[1].endswith(")"):

        if parts[1][:-1] in VARIANTS:
            return parts[0].strip()

    return name.strip()


def normalize_text(value):

    value = str(value or "").lower()

    value = re.sub(
        r"[^a-z0-9\s]",
        " ",
        value
    )

    return re.sub(
        r"\s+",
        " ",
        value
    ).strip()


def tokenize(value):
    return set(normalize_text(value).split())


# =========================================================
# BUILD UNIQUE DISH VOCABULARY
# =========================================================

BASE_DISH_NAMES = list(
    dict.fromkeys(
        get_base_name(name)
        for name in dish_names
        if isinstance(name, str) and name.strip()
    )
)

NORMALIZED_DISH_NAMES = {
    normalize_text(name): name
    for name in BASE_DISH_NAMES
}

DISH_WORDS = sorted({
    word
    for name in BASE_DISH_NAMES
    for word in normalize_text(name).split()
    if len(word) >= 4
})


# =========================================================
# PROFILE LOOKUP
# =========================================================

profile_lookup = {}

for profile in profiles:

    name = profile.get("dish_name")
    description = profile.get("semantic_description")

    if name and description:

        base_name = get_base_name(name)

        profile_lookup[
            normalize_text(base_name)
        ] = description


# =========================================================
# LOCAL EMBEDDING MODEL
# =========================================================

model = ONNXSentenceEncoder()


# =========================================================
# QUERY STOP WORDS
# =========================================================

STOP_WORDS = {
    "a", "an", "the", "i", "m", "am", "my", "me",
    "want", "need", "some", "something", "anything",
    "please", "food", "dish", "dishes", "meal", "meals",
    "for", "give", "show", "find", "recommend", "suggest",
    "like", "any", "and", "with", "in", "at", "to",
    "of", "it", "this", "that", "there", "good",
    "craving", "crave", "hungry", "maybe", "actually",
    "order", "buy", "get", "me",
    "arrive", "arrives", "arrival", "delivered",
    "delivery", "within", "minutes", "minute",
    "mins", "hours", "hour", "under", "below",
    "budget", "price", "cheap", "available",
    "availability", "restaurant", "restaurants"
}


def get_query_tokens(food_intent):
    return tokenize(food_intent) - STOP_WORDS


# =========================================================
# SPELLING CORRECTION
# =========================================================

@lru_cache(maxsize=512)
def correct_dish_word(word):

    word = normalize_text(word)

    if not word or len(word) < 4:
        return word

    if word in DISH_WORDS:
        return word

    matches = get_close_matches(
        word,
        DISH_WORDS,
        n=1,
        cutoff=0.84
    )

    if matches:
        return matches[0]

    return word


def correct_food_intent(food_intent):

    if not food_intent:
        return food_intent

    normalized_query = normalize_text(food_intent)

    if not normalized_query:
        return food_intent

    # Exact dish-name match.
    if normalized_query in NORMALIZED_DISH_NAMES:
        return NORMALIZED_DISH_NAMES[normalized_query]

    query_words = normalized_query.split()

    # Correct individual misspelled words using menu vocabulary.
    corrected_words = [
        correct_dish_word(word)
        for word in query_words
    ]

    corrected_query = " ".join(corrected_words)

    # Check whether the corrected query is an exact dish name.
    if corrected_query in NORMALIZED_DISH_NAMES:
        return NORMALIZED_DISH_NAMES[corrected_query]

    # Check whole-name similarity for phrases with spelling errors.
    # Avoid matching very short or generic requests.
    if len(query_words) >= 2:

        candidates = []

        for normalized_name, original_name in (
            NORMALIZED_DISH_NAMES.items()
        ):

            name_words = normalized_name.split()

            # Avoid matching unrelated phrases with very different lengths.
            if abs(len(name_words) - len(query_words)) > 1:
                continue

            similarity = SequenceMatcher(
                None,
                corrected_query,
                normalized_name
            ).ratio()

            if similarity >= 0.84:
                candidates.append(
                    (similarity, original_name)
                )

        if candidates:

            candidates.sort(
                key=lambda item: item[0],
                reverse=True
            )

            best_score, best_name = candidates[0]

            # Require a clear advantage over the next candidate.
            if (
                len(candidates) == 1
                or best_score - candidates[1][0] >= 0.04
            ):
                return best_name

    return corrected_query


# =========================================================
# FAISS SCORE CONVERSION
# =========================================================

def convert_faiss_score(score):

    """
    Convert FAISS scores into a cosine-like similarity.

    Inner product:
        Normalized vectors produce cosine similarity.

    Squared L2:
        For normalized vectors, cosine similarity = 1 - distance / 2.
    """

    score = float(score)

    if index.metric_type == faiss.METRIC_L2:
        return 1.0 - (score / 2.0)

    return score


# =========================================================
# SEMANTIC DISH SEARCH
# =========================================================

def search_semantic_dishes(food_intent):

    if not food_intent or not dish_names:
        return {}

    # Correct spelling against actual menu vocabulary.
    corrected_intent = correct_food_intent(
        food_intent
    )

    query_embedding = model.encode(
        [corrected_intent],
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

    query_tokens = get_query_tokens(
        corrected_intent
    )

    semantic_scores = {}

    for raw_score, idx in zip(
        scores[0],
        indices[0]
    ):

        if idx < 0 or idx >= len(dish_names):
            continue

        dish_name = dish_names[idx]

        base_name = get_base_name(
            dish_name
        )

        normalized_name = normalize_text(
            base_name
        )

        name_tokens = tokenize(
            base_name
        )

        description = profile_lookup.get(
            normalized_name,
            ""
        )

        description_tokens = tokenize(
            description
        )

        semantic_score = convert_faiss_score(
            raw_score
        )

        keyword_score = 0.0

        if query_tokens:

            matched_tokens = sum(
                1.0 if token in name_tokens
                else 0.4 if token in description_tokens
                else 0.0
                for token in query_tokens
            )

            keyword_score = (
                matched_tokens / len(query_tokens)
            )

        final_score = (
            0.65 * semantic_score
            + 0.35 * keyword_score
        )

        semantic_scores[base_name] = max(
            semantic_scores.get(
                base_name,
                float("-inf")
            ),
            final_score
        )

    return semantic_scores
