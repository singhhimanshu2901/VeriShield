"""
tier1_model.py
--------------
Module 3: Fast Triage Engine (Tier 1).

Hybrid triage scorer combining the local LightGBM classifier with a
transparent heuristic signal layer. This ensures that even when a platform
blocks scraping (empty bio / missing follower counts), handle entropy and
irregular-character signals still produce distinct, meaningful risk scores.
"""

import os
from typing import Optional

import numpy as np

from config import settings
from features import FeatureVector

_lgbm_model = None


def _heuristic_score(fv: FeatureVector) -> float:
    """
    Transparent rule-based scorer combining normalized metadata, handle,
    scam-similarity, and irregularity signals.
    """
    ratio_signal = min(fv.follower_ratio / 1000.0, 1.0) if fv.follower_ratio > 50 else 0.0
    # Typical clean handles have entropy ~2.5-3.4; random gibberish climbs past 3.8-4.5
    entropy_signal = float(np.clip((fv.handle_entropy - 2.2) / 2.2, 0.0, 1.0))
    scam_signal = float(np.clip(fv.scam_similarity, 0.0, 1.0))
    unicode_signal = float(np.clip(fv.unicode_irregularity * 6.0, 0.0, 1.0))
    avatar_signal = float(np.clip(fv.avatar_risk, 0.0, 1.0))
    empty_bio_signal = 1.0 if fv.text_length == 0 else 0.0

    score = (
        0.10 * ratio_signal
        + 0.30 * entropy_signal
        + 0.25 * scam_signal
        + 0.20 * unicode_signal
        + 0.10 * avatar_signal
        + 0.05 * empty_bio_signal
    )
    return float(np.clip(score, 0.0, 1.0))


def _load_lgbm():
    global _lgbm_model
    if _lgbm_model is None and os.path.exists(settings.TIER1_MODEL_PATH):
        import lightgbm as lgb
        _lgbm_model = lgb.Booster(model_file=settings.TIER1_MODEL_PATH)
    return _lgbm_model


def predict(fv: FeatureVector) -> float:
    """
    Returns P(Fake) in [0, 1].
    Blends the trained LightGBM model with heuristic signals so sparse or
    scrape-blocked profiles still differentiate based on handle risk.
    """
    heuristic = _heuristic_score(fv)
    model = _load_lgbm()

    if model is None:
        return heuristic

    x = fv.as_array().reshape(1, -1)
    lgbm_score = float(model.predict(x)[0])

    # If ingestion was sparse/blocked (no bio and no follower ratio),
    # lean more on heuristic handle signals instead of a flat LightGBM leaf.
    is_sparse = (fv.text_length == 0 and fv.follower_ratio == 0)
    if is_sparse:
        blended = 0.30 * lgbm_score + 0.70 * heuristic
    else:
        blended = 0.70 * lgbm_score + 0.30 * heuristic

    # Strong boost if handle/bio contains irregular/invalid characters
    if fv.unicode_irregularity > 0.15:
        blended = max(blended, 0.68)

    return float(np.clip(blended, 0.0, 1.0))


def train(X: np.ndarray, y: np.ndarray, save_path: Optional[str] = None) -> None:
    """
    Train a LightGBM binary classifier on labeled data.

    X: (n_samples, n_features) array matching FeatureVector.as_array() order
    y: (n_samples,) binary labels, 1 = fake, 0 = genuine
    """
    import lightgbm as lgb
    from sklearn.model_selection import train_test_split

    save_path = save_path or settings.TIER1_MODEL_PATH
    os.makedirs(os.path.dirname(save_path) or ".", exist_ok=True)

    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y if len(set(y)) > 1 else None
    )

    train_data = lgb.Dataset(X_train, label=y_train)
    val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)

    params = {
        "objective": "binary",
        "metric": "auc",
        "verbosity": -1,
        "boosting_type": "gbdt",
        "learning_rate": 0.05,
        "num_leaves": 15,
    }

    booster = lgb.train(
        params,
        train_data,
        num_boost_round=200,
        valid_sets=[val_data],
        callbacks=[lgb.early_stopping(stopping_rounds=20, verbose=False)],
    )
    booster.save_model(save_path)
    print(f"Tier-1 model trained and saved to {save_path}")