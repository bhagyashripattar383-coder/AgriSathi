r"""
AgriSathi Local Plant Disease Classifier Trainer
------------------------------------------------
Downloads a real public subset of PlantVillage leaf images (Tomato, Potato,
Maize/Corn classes) from GitHub, extracts color/lesion/texture features, and
trains + cross-validates Scikit-learn classifiers locally so Plant Disease
Detection works even WITHOUT a paid cloud Vision API key.

Run from project root:
    backend\.venv\Scripts\python.exe backend\ml\train_disease_model.py
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import httpx
import joblib
import numpy as np
from PIL import Image
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

ML_DIR = Path(__file__).resolve().parent
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

from leaf_features import extract_leaf_features  # noqa: E402

DATA_DIR = ML_DIR / "data" / "plantvillage"
ARTIFACTS_DIR = ML_DIR / "artifacts"
MODEL_PATH = ARTIFACTS_DIR / "disease_classifier.joblib"
METRICS_PATH = ARTIFACTS_DIR / "disease_model_metrics.json"

REPO_API = "https://api.github.com/repos/spMohanty/PlantVillage-Dataset/contents/raw/color"

CLASSES: list[str] = [
    "Tomato___healthy",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Bacterial_spot",
    "Potato___healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Corn_(maize)___healthy",
    "Corn_(maize)___Common_rust_",
]
IMAGES_PER_CLASS = 45


def _download_one(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 1000:
        return True
    try:
        resp = httpx.get(url, timeout=20.0, follow_redirects=True, headers={"User-Agent": "AgriSathi"})
        resp.raise_for_status()
        dest.write_bytes(resp.content)
        return True
    except Exception:
        return False


def download_subset() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "AgriSathi"}

    with httpx.Client(timeout=20.0, headers=headers) as client:
        for cls in CLASSES:
            cls_dir = DATA_DIR / cls
            cls_dir.mkdir(parents=True, exist_ok=True)
            existing = list(cls_dir.glob("*.JPG")) + list(cls_dir.glob("*.jpg")) + list(cls_dir.glob("*.png"))
            if len(existing) >= IMAGES_PER_CLASS:
                print(f"[cached] {cls}: {len(existing)} images")
                continue

            resp = client.get(f"{REPO_API}/{cls}")
            resp.raise_for_status()
            items = [x for x in resp.json() if isinstance(x, dict) and x.get("download_url")][:IMAGES_PER_CLASS]

            tasks = []
            with ThreadPoolExecutor(max_workers=8) as pool:
                for item in items:
                    dest = cls_dir / item["name"]
                    tasks.append(pool.submit(_download_one, item["download_url"], dest))
                ok_count = sum(1 for f in as_completed(tasks) if f.result())
            print(f"[downloaded] {cls}: {ok_count}/{len(items)} images")


def load_dataset() -> tuple[np.ndarray, np.ndarray]:
    X_list: list[np.ndarray] = []
    y_list: list[str] = []

    for cls in CLASSES:
        cls_dir = DATA_DIR / cls
        if not cls_dir.exists():
            continue
        files = sorted(
            [p for p in cls_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
        )[:IMAGES_PER_CLASS]
        for path in files:
            try:
                with Image.open(path) as img:
                    feat = extract_leaf_features(img)
                X_list.append(feat)
                y_list.append(cls)
            except Exception:
                continue

    return np.vstack(X_list), np.array(y_list)


def main() -> None:
    print("Preparing real PlantVillage leaf image subset...")
    download_subset()

    X, y = load_dataset()
    print(f"\nExtracted features: {X.shape[0]} images, {X.shape[1]} features, {len(set(y))} classes")
    print("-" * 72)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    candidates = {
        "Random Forest": RandomForestClassifier(n_estimators=250, random_state=42, n_jobs=-1),
        "Extra Trees": ExtraTreesClassifier(n_estimators=300, random_state=42, n_jobs=-1),
        "RBF SVM": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", SVC(kernel="rbf", C=10.0, probability=True, random_state=42)),
            ]
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    comparison: list[dict] = []
    best_name = ""
    best_model = None
    best_score = -1.0
    best_test_acc = 0.0
    best_test_f1 = 0.0

    for name, model in candidates.items():
        scores = cross_val_score(model, X_train, y_train, cv=cv, scoring="accuracy")
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        test_acc = float(accuracy_score(y_test, preds))
        test_f1 = float(f1_score(y_test, preds, average="macro"))
        cv_mean = float(scores.mean())
        cv_std = float(scores.std())

        print(
            f"{name:16s} | CV Acc: {cv_mean * 100:6.2f}% (±{cv_std * 100:.2f}%) "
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
        if cv_mean > best_score:
            best_score = cv_mean
            best_name = name
            best_model = model
            best_test_acc = test_acc
            best_test_f1 = test_f1

    assert best_model is not None
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": best_model,
            "model_name": best_name,
            "classes": sorted(set(y.tolist())),
        },
        MODEL_PATH,
    )

    metrics = {
        "selected_model": best_name,
        "dataset": "PlantVillage (real leaf images subset)",
        "dataset_images": int(X.shape[0]),
        "num_features": int(X.shape[1]),
        "num_classes": int(len(set(y.tolist()))),
        "classes": sorted(set(y.tolist())),
        "test_accuracy": round(best_test_acc, 4),
        "macro_f1": round(best_test_f1, 4),
        "model_comparison": comparison,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print("-" * 72)
    print(f"Saved best model ({best_name}) -> {MODEL_PATH}")
    print(f"Saved metrics -> {METRICS_PATH}")


if __name__ == "__main__":
    main()
