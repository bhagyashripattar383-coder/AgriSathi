"""
AgriSathi Crop Recommendation Model Trainer
-------------------------------------------
Trains and evaluates multiple Scikit-learn classifiers on the real public
Crop Recommendation dataset (N, P, K, temperature, humidity, ph, rainfall -> crop).
Saves the best-performing model and full evaluation metrics for the API.

Run from backend/:
    python ml/train_crop_model.py
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

ML_DIR = Path(__file__).resolve().parent
DATA_PATH = ML_DIR / "data" / "crop_recommendation.csv"
ARTIFACTS_DIR = ML_DIR / "artifacts"
MODEL_PATH = ARTIFACTS_DIR / "crop_recommender.joblib"
METRICS_PATH = ARTIFACTS_DIR / "crop_model_metrics.json"

FEATURE_COLUMNS = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
TARGET_COLUMN = "label"


def main() -> None:
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found at {DATA_PATH}. Please place the real crop_recommendation.csv there first."
        )

    df = pd.read_csv(DATA_PATH)
    missing_cols = [c for c in FEATURE_COLUMNS + [TARGET_COLUMN] if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Dataset is missing expected columns: {missing_cols}")

    df = df.dropna(subset=FEATURE_COLUMNS + [TARGET_COLUMN]).copy()
    df[TARGET_COLUMN] = df[TARGET_COLUMN].astype(str).str.strip().str.lower()

    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    candidates = {
        "Decision Tree": DecisionTreeClassifier(random_state=42, max_depth=14),
        "Gaussian Naive Bayes": GaussianNB(),
        "RBF SVM": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", SVC(kernel="rbf", probability=True, C=3.0, random_state=42)),
            ]
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=200,
            max_depth=None,
            min_samples_split=2,
            random_state=42,
            n_jobs=-1,
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    comparison: list[dict] = []
    best_name = ""
    best_model = None
    best_score = -1.0
    best_test_acc = 0.0
    best_test_f1 = 0.0

    print(f"Loaded dataset: {len(df)} rows, {y.nunique()} crop classes")
    print("-" * 68)
    for name, model in candidates.items():
        cv_scores = cross_val_score(model, X_train, y_train, cv=cv, scoring="accuracy")
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        test_acc = float(accuracy_score(y_test, preds))
        test_f1 = float(f1_score(y_test, preds, average="macro"))
        cv_mean = float(cv_scores.mean())
        cv_std = float(cv_scores.std())

        print(
            f"{name:22s} | CV Acc: {cv_mean * 100:6.2f}% (±{cv_std * 100:.2f}%) "
            f"| Test Acc: {test_acc * 100:6.2f}% | Macro F1: {test_f1 * 100:6.2f}%"
        )

        comparison.append(
            {
                "model": name,
                "cv_accuracy": round(cv_mean, 4),
                "cv_std": round(cv_std, 4),
                "test_accuracy": round(test_acc, 4),
                "macro_f1": round(test_f1, 4),
            }
        )

        # Prefer highest CV accuracy, breaking ties with Random Forest for robust probability calibration
        tie_bonus = 0.0005 if name == "Random Forest" else 0.0
        if (cv_mean + tie_bonus) > best_score:
            best_score = cv_mean + tie_bonus
            best_name = name
            best_model = model
            best_test_acc = test_acc
            best_test_f1 = test_f1

    assert best_model is not None

    # Refit selected model on full training split already done; capture feature importance if available
    feature_importances: dict[str, float] = {}
    if hasattr(best_model, "feature_importances_"):
        feature_importances = {
            col: round(float(val), 4)
            for col, val in zip(FEATURE_COLUMNS, best_model.feature_importances_)
        }

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model": best_model,
        "model_name": best_name,
        "features": FEATURE_COLUMNS,
        "classes": sorted(y.unique().tolist()),
    }
    joblib.dump(bundle, MODEL_PATH)

    metrics = {
        "selected_model": best_name,
        "test_accuracy": round(best_test_acc, 4),
        "macro_f1": round(best_test_f1, 4),
        "dataset_rows": int(len(df)),
        "num_classes": int(y.nunique()),
        "classes": sorted(y.unique().tolist()),
        "features": FEATURE_COLUMNS,
        "feature_importances": feature_importances,
        "model_comparison": comparison,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print("-" * 68)
    print(f"Saved best model ({best_name}) to: {MODEL_PATH}")
    print(f"Saved evaluation metrics to: {METRICS_PATH}")


if __name__ == "__main__":
    main()
