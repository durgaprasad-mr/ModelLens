"""Deterministic, dependency-free analysis of text/vision model outputs.

These metrics describe *lexical* properties only: length, readability, and
how similar the wording of two answers is. They do not measure factual
correctness or answer quality, and the README says so explicitly.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from itertools import combinations
from typing import Any, Iterable

_WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_SENTENCE_END = re.compile(r"[.!?]+(?:\s|$)")
_VOWEL_GROUP = re.compile(r"[aeiouy]+")
MAX_ANALYZED_CHARS = 100_000


def tokenize(text: Any) -> list[str]:
    if not isinstance(text, str):
        return []
    return _WORD.findall(text[:MAX_ANALYZED_CHARS].lower())


def _syllables(word: str) -> int:
    groups = len(_VOWEL_GROUP.findall(word))
    if word.endswith("e") and groups > 1:
        groups -= 1
    return max(1, groups)


def text_stats(text: Any) -> dict[str, Any]:
    """Length/readability stats; empty or non-string input yields zeroes."""
    tokens = tokenize(text)
    words = len(tokens)
    sentences = max(1, len(_SENTENCE_END.findall(text))) if words and isinstance(text, str) else 0
    syllables = sum(_syllables(token) for token in tokens)
    flesch = None
    if words and sentences:
        flesch = round(206.835 - 1.015 * (words / sentences) - 84.6 * (syllables / words), 1)
    return {
        "characters": len(text) if isinstance(text, str) else 0,
        "words": words,
        "sentences": sentences,
        "unique_words": len(set(tokens)),
        "lexical_diversity": round(len(set(tokens)) / words, 4) if words else 0.0,
        "avg_sentence_words": round(words / sentences, 2) if sentences else 0.0,
        "flesch_reading_ease": flesch,
    }


def cosine_similarity(left: Iterable[str], right: Iterable[str]) -> float:
    """Term-frequency cosine similarity in [0, 1]; 0 when either is empty."""
    a, b = Counter(left), Counter(right)
    if not a or not b:
        return 0.0
    dot = sum(count * b.get(term, 0) for term, count in a.items())
    norm = math.sqrt(sum(c * c for c in a.values())) * math.sqrt(sum(c * c for c in b.values()))
    return round(dot / norm, 4) if norm else 0.0


def jaccard_similarity(left: Iterable[str], right: Iterable[str]) -> float:
    a, b = set(left), set(right)
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a | b), 4)


def analyze_outputs(outputs: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    """Compare succeeded text outputs.

    ``outputs`` items need ``key``/``name``/``text``. Returns ``None`` when
    fewer than two outputs have usable text, so image runs and single-model
    runs simply omit the analysis block instead of showing empty metrics.
    """
    entries = []
    for item in outputs or []:
        if not isinstance(item, dict):
            continue
        tokens = tokenize(item.get("text"))
        if not tokens:
            continue
        entries.append({
            "key": str(item.get("key", "")),
            "name": str(item.get("name", item.get("key", ""))),
            "tokens": tokens,
            "stats": text_stats(item.get("text")),
        })
    if len(entries) < 2:
        return None

    pairs = []
    consensus: dict[str, list[float]] = {entry["key"]: [] for entry in entries}
    for left, right in combinations(entries, 2):
        cosine = cosine_similarity(left["tokens"], right["tokens"])
        pairs.append({
            "left": left["key"],
            "right": right["key"],
            "cosine_similarity": cosine,
            "jaccard_similarity": jaccard_similarity(left["tokens"], right["tokens"]),
        })
        consensus[left["key"]].append(cosine)
        consensus[right["key"]].append(cosine)

    models = []
    for entry in entries:
        scores = consensus[entry["key"]]
        models.append({
            "key": entry["key"],
            "name": entry["name"],
            **entry["stats"],
            "consensus_score": round(sum(scores) / len(scores), 4) if scores else 0.0,
        })
    ranked = sorted(models, key=lambda model: model["consensus_score"], reverse=True)
    word_counts = [model["words"] for model in models]
    return {
        "method": "term-frequency cosine + Jaccard lexical similarity; not a correctness score",
        "models": models,
        "pairs": pairs,
        "most_consensus": ranked[0]["key"],
        "most_divergent": ranked[-1]["key"],
        "mean_pairwise_cosine": round(
            sum(pair["cosine_similarity"] for pair in pairs) / len(pairs), 4
        ),
        "word_count_range": [min(word_counts), max(word_counts)],
    }
