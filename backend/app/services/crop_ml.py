"""
Service wrapper for the trained Scikit-learn Crop Recommendation model.
Never returns hardcoded/fake predictions: if the model artifact is missing,
raises a clear HTTP 503 telling the user to run `python ml/train_crop_model.py`.
"""

from __future__ import annotations

import json
from typing import Any

import joblib
import pandas as pd
from fastapi import HTTPException, status

from app.core.config import settings

_MODEL_CACHE: dict[str, Any] | None = None
_METRICS_CACHE: dict[str, Any] | None = None


def is_model_ready() -> bool:
    return settings.ML_MODEL_PATH.exists() and settings.ML_METRICS_PATH.exists()


def _load_bundle() -> dict[str, Any]:
    global _MODEL_CACHE
    if _MODEL_CACHE is not None:
        return _MODEL_CACHE

    if not settings.ML_MODEL_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Crop recommendation ML model is not trained yet. "
                "Run `python ml/train_crop_model.py` inside the backend folder first."
            ),
        )
    _MODEL_CACHE = joblib.load(settings.ML_MODEL_PATH)
    return _MODEL_CACHE


def get_model_metrics() -> dict[str, Any]:
    global _METRICS_CACHE
    if _METRICS_CACHE is not None:
        return _METRICS_CACHE

    if not settings.ML_METRICS_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Crop model metrics file not found. Run `python ml/train_crop_model.py` first.",
        )
    _METRICS_CACHE = json.loads(settings.ML_METRICS_PATH.read_text(encoding="utf-8"))
    return _METRICS_CACHE


def predict_crop(
    nitrogen: float,
    phosphorus: float,
    potassium: float,
    temperature: float,
    humidity: float,
    ph: float,
    rainfall: float,
) -> dict[str, Any]:
    """Run real Scikit-learn inference and return top recommended crop + probabilities."""
    bundle = _load_bundle()
    metrics = get_model_metrics()

    model = bundle["model"]
    features = bundle["features"]

    sample = pd.DataFrame(
        [
            {
                "N": nitrogen,
                "P": phosphorus,
                "K": potassium,
                "temperature": temperature,
                "humidity": humidity,
                "ph": ph,
                "rainfall": rainfall,
            }
        ],
        columns=features,
    )

    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(sample)[0]
        class_labels = list(model.classes_)
        ranked = sorted(
            zip(class_labels, probs),
            key=lambda item: float(item[1]),
            reverse=True,
        )
        top_crop, top_prob = ranked[0]
        top_alternatives = [
            {"crop": str(label), "probability": round(float(prob) * 100, 2)}
            for label, prob in ranked[:5]
        ]
        confidence = round(float(top_prob) * 100, 2)
    else:
        pred = str(model.predict(sample)[0])
        top_crop = pred
        confidence = round(float(metrics.get("test_accuracy", 0.0)) * 100, 2)
        top_alternatives = [{"crop": pred, "probability": confidence}]

    return {
        "recommended_crop": str(top_crop),
        "confidence": confidence,
        "top_alternatives": top_alternatives,
        "model_name": str(bundle.get("model_name", "Scikit-learn Classifier")),
        "model_accuracy": round(float(metrics.get("test_accuracy", 0.0)) * 100, 2),
    }
