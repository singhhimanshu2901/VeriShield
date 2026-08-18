"""
features.py
-----------
Module 2: Multimodal Feature Engineering Layer.

Converts a RawProfile into a numeric feature vector combining:
  1. Metadata / graph-style signals (ratios, entropy)
  2. NLP semantic signals (Sentence-Transformers embeddings + scam similarity)
  3. Vision signals (CLIP zero-shot avatar analysis)

The exact weighting/feature list is illustrative and meant to be tuned once
real labeled data is available.
"""

import io
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

import numpy as np

from config import settings
from ingestion import RawProfile

# Lazy-loaded heavy models (only loaded once, on first use)
_sentence_model = None
_clip_model = None
_clip_processor = None


def _get_sentence_model():
    global _sentence_model
    if _sentence_model is None:
        from sentence_transformers import SentenceTransformer
        _sentence_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
    return _sentence_model


def _get_clip():
    global _clip_model, _clip_processor
    if _clip_model is None:
        from transformers import CLIPModel, CLIPProcessor
        _clip_model = CLIPModel.from_pretrained(settings.CLIP_MODEL_NAME)
        _clip_processor = CLIPProcessor.from_pretrained(settings.CLIP_MODEL_NAME)
    return _clip_model, _clip_processor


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


def compute_scam_similarity(text: Optional[str]) -> float:
    """
    Cosine similarity between the profile bio embedding and a set of known
    scam-language reference phrases. Returns the maximum similarity found.
    """
    if not text or not text.strip():
        return 0.0
    model = _get_sentence_model()
    ref_embeddings = model.encode(settings.SCAM_REFERENCE_PHRASES, normalize_embeddings=True)
    text_embedding = model.encode([text], normalize_embeddings=True)[0]
    sims = ref_embeddings @ text_embedding
    return float(np.max(sims))


def compute_avatar_risk(avatar_bytes: Optional[bytes]) -> float:
    """
    Zero-shot CLIP comparison of the avatar image against risk-indicative
    concepts (e.g. "default avatar", "stock photo", "logo") vs
    "genuine personal photo". Returns a 0-1 risk score.
    """
    if not avatar_bytes:
        # Missing avatar is itself a mild risk signal
        return 0.5
    try:
        from PIL import Image
        import torch

        model, processor = _get_clip()
        image = Image.open(io.BytesIO(avatar_bytes)).convert("RGB")

        candidate_labels = [
            "a genuine personal photo of a real person",
            "a default placeholder avatar",
            "a stock photo or logo image",
        ]
        inputs = processor(text=candidate_labels, images=image, return_tensors="pt", padding=True)
        with torch.no_grad():
            outputs = model(**inputs)
        probs = outputs.logits_per_image.softmax(dim=1)[0].tolist()
        # risk = probability mass NOT on "genuine personal photo"
        risk = 1.0 - probs[0]
        return float(risk)
    except Exception:
        # If vision stack isn't available in this environment, fall back
        # to a neutral score rather than crashing the pipeline.
        return 0.5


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
