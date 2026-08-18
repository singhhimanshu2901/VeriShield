"""
features.py
-----------
Module 2: Multimodal Feature Engineering Layer.

Converts a RawProfile into a numeric feature vector combining:
  1. Metadata / graph-style signals (ratios, entropy)
  2. Lightweight NLP signals (word-overlap scam-similarity, no heavy models)
  3. Lightweight vision signals (basic image stats, no CLIP/torch)

This is a memory-lean version designed to run comfortably on free-tier
hosting (e.g. Render's 512MB free plan). It intentionally avoids
sentence-transformers / transformers / torch / CLIP, which together can use
well over 1GB of RAM once loaded and were causing out-of-memory crashes.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

import numpy as np

from config import settings
from ingestion import RawProfile


@dataclass
class FeatureVector:
    follower_ratio: float
    handle_entropy: float
    text_length: float
    scam_similarity: float
    unicode_irregularity: float
    avatar_risk: float

    def as_array(self) -> np.ndarray:
        return np.array([
            self.follower_ratio,
            self.handle_entropy,
            self.text_length,
            self.scam_similarity,
            self.unicode_irregularity,
            self.avatar_risk,
        ], dtype=float)

    def as_dict(self) -> dict:
        return {
            "follower_ratio": self.follower_ratio,
            "handle_entropy": self.handle_entropy,
            "text_length": self.text_length,
            "scam_similarity": self.scam_similarity,
            "unicode_irregularity": self.unicode_irregularity,
            "avatar_risk": self.avatar_risk,
        }


def shannon_entropy(text: str) -> float:
    """H(X) = -sum(p_i * log2(p_i)) over the character distribution of text."""
    if not text:
        return 0.0
    counts = Counter(text)
    total = len(text)
    probs = [c / total for c in counts.values()]
    return -sum(p * math.log2(p) for p in probs)


def compute_follower_ratio(followers: Optional[int], following: Optional[int]) -> float:
    followers = followers or 0
    following = following or 0
    return followers / max(following, 1)


def compute_unicode_irregularity(text: Optional[str]) -> float:
    """Rough proxy: fraction of non-ASCII / potential homoglyph characters."""
    if not text:
        return 0.0
    non_ascii = sum(1 for ch in text if ord(ch) > 127)
    return non_ascii / max(len(text), 1)


_WORD_RE = re.compile(r"[a-zA-Z]+")


def _tokenize(text: str) -> set:
    return set(w.lower() for w in _WORD_RE.findall(text))


def compute_scam_similarity(text: Optional[str]) -> float:
    """
    Lightweight scam-language signal using word-overlap (Jaccard similarity)
    against known scam reference phrases, instead of a heavy sentence-
    embedding model. This trades some semantic nuance for a much smaller
    memory footprint -- no ML model needs to be loaded into RAM at all.
    """
    if not text or not text.strip():
        return 0.0

    text_tokens = _tokenize(text)
    if not text_tokens:
        return 0.0

    best = 0.0
    for phrase in settings.SCAM_REFERENCE_PHRASES:
        phrase_tokens = _tokenize(phrase)
        if not phrase_tokens:
            continue
        overlap = len(text_tokens & phrase_tokens)
        union = len(text_tokens | phrase_tokens)
        jaccard = overlap / union if union else 0.0
        best = max(best, jaccard)

    # Also give partial credit for exact substring hits (e.g. "wallet", "verify now")
    lowered = text.lower()
    hit_bonus = 0.0
    for phrase in settings.SCAM_REFERENCE_PHRASES:
        key_terms = [w for w in _tokenize(phrase) if len(w) > 4]
        hits = sum(1 for term in key_terms if term in lowered)
        if key_terms:
            hit_bonus = max(hit_bonus, hits / len(key_terms))

    return float(np.clip(max(best, hit_bonus * 0.6), 0.0, 1.0))


def compute_avatar_risk(avatar_bytes: Optional[bytes]) -> float:
    """
    Lightweight avatar heuristic (no CLIP / vision model loaded into RAM).

    Uses simple, cheap signals derived from the raw image bytes:
      - Missing avatar entirely -> moderate risk (common bot pattern)
      - Very small file size -> likely a low-effort/placeholder image
      - Otherwise -> neutral/low risk
    """
    if not avatar_bytes:
        return 0.5  # missing avatar is a mild risk signal

    size_kb = len(avatar_bytes) / 1024
    if size_kb < 5:
        # Extremely small images are often default/placeholder avatars
        return 0.7
    if size_kb < 15:
        return 0.4
    return 0.15


def build_feature_vector(profile: RawProfile) -> FeatureVector:
    """Main entry point for Module 2: RawProfile -> FeatureVector."""
    handle_source = profile.handle or (profile.title or "")
    text_source = profile.bio or profile.description or ""

    return FeatureVector(
        follower_ratio=compute_follower_ratio(profile.followers, profile.following),
        handle_entropy=shannon_entropy(re.sub(r"\s+", "", handle_source)),
        text_length=float(len(text_source)),
        scam_similarity=compute_scam_similarity(text_source),
        unicode_irregularity=compute_unicode_irregularity(text_source),
        avatar_risk=compute_avatar_risk(profile.avatar_bytes),
    )