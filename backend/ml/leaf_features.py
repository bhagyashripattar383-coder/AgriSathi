"""
Shared image feature extractor for AgriSathi's local Scikit-learn
Plant Disease Classifier (used identically during training and inference).
"""

from __future__ import annotations

import numpy as np
from PIL import Image


def extract_leaf_features(img: Image.Image) -> np.ndarray:
    """
    Convert a PIL leaf image into a compact numerical feature vector capturing:
    - RGB color histograms (16 bins x 3 channels)
    - HSV color histograms (16 bins x 3 channels)
    - Global & center-crop RGB/HSV mean and std
    - Agronomic color ratios (healthy green, yellowing/chlorosis, brown/necrosis, dark spots, pale/white)
    - Edge / texture gradient statistics (grayscale X/Y differences)
    """
    rgb_img = img.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR)
    rgb = np.asarray(rgb_img, dtype=np.float32) / 255.0
    hsv = np.asarray(rgb_img.convert("HSV"), dtype=np.float32) / 255.0

    feats: list[np.ndarray] = []

    # 1. Normalized RGB histograms (48 features)
    for ch in range(3):
        hist, _ = np.histogram(rgb[:, :, ch], bins=16, range=(0.0, 1.0), density=True)
        feats.append(hist / (hist.sum() + 1e-8))

    # 2. Normalized HSV histograms (48 features)
    for ch in range(3):
        hist, _ = np.histogram(hsv[:, :, ch], bins=16, range=(0.0, 1.0), density=True)
        feats.append(hist / (hist.sum() + 1e-8))

    # 3. Global mean & std for RGB and HSV (12 features)
    for arr in (rgb, hsv):
        feats.append(arr.mean(axis=(0, 1)))
        feats.append(arr.std(axis=(0, 1)))

    # 4. Center crop (64x64) RGB & HSV mean/std (12 features)
    rgb_c = rgb[32:96, 32:96, :]
    hsv_c = hsv[32:96, 32:96, :]
    for arr in (rgb_c, hsv_c):
        feats.append(arr.mean(axis=(0, 1)))
        feats.append(arr.std(axis=(0, 1)))

    # 5. Leaf-health agronomic color ratios on RGB & HSV (6 features)
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    h, s, v = hsv[:, :, 0] * 360.0, hsv[:, :, 1], hsv[:, :, 2]

    green_mask = (g > r * 1.04) & (g > b * 1.08) & (v > 0.15)
    yellow_mask = (h >= 38) & (h <= 72) & (s > 0.25) & (v > 0.30)
    brown_mask = (h >= 12) & (h < 38) & (s > 0.20) & (v > 0.12) & (v < 0.72)
    dark_spot_mask = (v < 0.18) & (s > 0.10)
    excess_green = float((2.0 * g - r - b).mean())
    green_red_ratio = float((g.mean() + 1e-5) / (r.mean() + 1e-5))

    ratios = np.array(
        [
            float(green_mask.mean()),
            float(yellow_mask.mean()),
            float(brown_mask.mean()),
            float(dark_spot_mask.mean()),
            excess_green,
            green_red_ratio,
        ],
        dtype=np.float32,
    )
    feats.append(ratios)

    # 6. Texture / lesion edge energy from grayscale finite differences (6 features)
    gray = 0.299 * r + 0.587 * g + 0.114 * b
    dx = np.abs(np.diff(gray, axis=1))
    dy = np.abs(np.diff(gray, axis=0))
    lap = np.abs(
        gray[1:-1, 1:-1] * 4.0
        - gray[:-2, 1:-1]
        - gray[2:, 1:-1]
        - gray[1:-1, :-2]
        - gray[1:-1, 2:]
    )
    texture = np.array(
        [
            float(dx.mean()),
            float(dx.std()),
            float(dy.mean()),
            float(dy.std()),
            float(lap.mean()),
            float(lap.std()),
        ],
        dtype=np.float32,
    )
    feats.append(texture)

    return np.concatenate(feats).astype(np.float32)


def leaf_greenness_score(img: Image.Image) -> float:
    """Roughly estimate how much of the image looks like foliage/soil colors (0..1)."""
    rgb_img = img.convert("RGB").resize((96, 96), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb_img, dtype=np.float32) / 255.0
    hsv = np.asarray(rgb_img.convert("HSV"), dtype=np.float32) / 255.0
    h = hsv[:, :, 0] * 360.0
    s = hsv[:, :, 1]
    v = hsv[:, :, 2]
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    foliage = ((g > r * 0.92) & (g > b * 0.98) & (v > 0.12)) | ((h >= 20) & (h <= 155) & (s > 0.18) & (v > 0.15))
    return float(foliage.mean())
