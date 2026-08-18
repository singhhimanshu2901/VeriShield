"""
train_tier1.py
---------------
Helper script to train the Tier-1 LightGBM classifier.

This ships with a SYNTHETIC data generator so you can run the whole
pipeline end-to-end immediately for demo/testing purposes. For a real
project, replace `generate_synthetic_dataset()` with a loader for your own
labeled dataset (CSV/DB of real feature vectors + fake/genuine labels).

Run:
    python train_tier1.py
"""

import numpy as np

from tier1_model import train


def generate_synthetic_dataset(n_samples: int = 2000, seed: int = 42):
    """
    Creates a synthetic labeled dataset shaped like FeatureVector.as_array():
    [follower_ratio, handle_entropy, text_length, scam_similarity,
     unicode_irregularity, avatar_risk]

    Fake profiles are simulated to have higher scam_similarity, higher
    unicode_irregularity, higher avatar_risk, and shorter bios on average.
    """
    rng = np.random.default_rng(seed)
    n_fake = n_samples // 2
    n_real = n_samples - n_fake

    real = np.column_stack([
        rng.normal(2, 1.5, n_real).clip(0, 20),        # follower_ratio
        rng.normal(3.5, 0.5, n_real).clip(0, 5),         # handle_entropy
        rng.normal(120, 40, n_real).clip(0, 300),        # text_length
        rng.beta(2, 8, n_real),                          # scam_similarity (low)
        rng.beta(1, 20, n_real),                         # unicode_irregularity (low)
        rng.beta(2, 6, n_real),                          # avatar_risk (low)
    ])

    fake = np.column_stack([
        rng.normal(15, 10, n_fake).clip(0, 100),         # follower_ratio
        rng.normal(4.2, 0.4, n_fake).clip(0, 5),          # handle_entropy
        rng.normal(40, 30, n_fake).clip(0, 300),          # text_length
        rng.beta(6, 3, n_fake),                           # scam_similarity (high)
        rng.beta(4, 8, n_fake),                           # unicode_irregularity (higher)
        rng.beta(6, 3, n_fake),                           # avatar_risk (high)
    ])

    X = np.vstack([real, fake])
    y = np.array([0] * n_real + [1] * n_fake)

    # Shuffle
    idx = rng.permutation(len(X))
    return X[idx], y[idx]


if __name__ == "__main__":
    print("Generating synthetic training data (replace with real labeled data for production)...")
    X, y = generate_synthetic_dataset()
    print(f"Dataset shape: {X.shape}, positive (fake) rate: {y.mean():.2f}")

    print("Training Tier-1 LightGBM model...")
    train(X, y)
    print("Done. Model saved — main.py will now use the trained model automatically.")
