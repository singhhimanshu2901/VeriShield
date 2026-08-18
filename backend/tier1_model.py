"""
tier1_model.py
--------------
Module 3: Fast Triage Engine (Tier 1).

A local, low-latency gradient-boosted classifier (LightGBM) that takes a
FeatureVector and returns P(Fake) — the estimated probability that a
profile is deceptive/suspicious.

This module also provides a `train()` helper so the model can be retrained
on labeled data once it's available. Until trained, `predict()` falls back
to a transparent, rule-based heuristic score so the rest of the pipeline is
runnable end-to-end out of the box (clearly marked as a placeholder).
"""

import os
from typing import Optional

import numpy as np

from config import settings
from features import FeatureVector

_lgbm_model = None


def _heuristic_score(fv: FeatureVector) -> float:
    """
    Transparent placeholder scorer used ONLY when no trained model file
    exists yet. Combines normalized signals with hand-picked weights.
    Replace this by training a real model with `train()` on labeled data.
    """
    ratio_signal = min(fv.follower_ratio / 1000.0, 1.0) if fv.follower_ratio > 50 else 0.0
    entropy_signal = min(fv.handle_entropy / 4.5, 1.0)
    scam_signal = max(fv.scam_similarity, 0.0)
    unicode_signal = min(fv.unicode_irregularity * 5, 1.0)
    avatar_signal = fv.avatar_risk
    empty_bio_signal = 1.0 if fv.text_length == 0 else 0.0

    score = (
        0.15 * ratio_signal
        + 0.15 * entropy_signal
        + 0.30 * scam_signal
        + 0.15 * unicode_signal
        + 0.15 * avatar_signal
        + 0.10 * empty_bio_signal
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
    Uses the trained LightGBM model if present at settings.TIER1_MODEL_PATH,
    otherwise falls back to the transparent heuristic above.
    """
    model = _load_lgbm()
    if model is not None:
        x = fv.as_array().reshape(1, -1)
        return float(model.predict(x)[0])
    return _heuristic_score(fv)


def train(X: np.ndarray, y: np.ndarray, save_path: Optional[str] = None) -> None:
    """
    Train a LightGBM binary classifier on labeled data.

    X: (n_samples, n_features) array matching FeatureVector.as_array() order
    y: (n_samples,) binary labels, 1 = fake, 0 = genuine

    Example:
        from tier1_model import train
        train(X_train, y_train)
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
