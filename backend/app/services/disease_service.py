"""
Module 7: Real Plant Disease Detection Service.
Supports TWO real, non-fake backends:
1. Cloud Multimodal Vision AI (Google Gemini Vision or OpenAI Vision) when
   GEMINI_API_KEY or OPENAI_API_KEY is configured in backend/.env.
2. Local Offline Scikit-learn Classifier trained on a real public PlantVillage
   leaf image subset (Tomato, Potato, Maize/Corn — 9 classes) saved at
   backend/ml/artifacts/disease_classifier.joblib.

Never generates fake/random disease results. If neither backend is available,
returns an honest HTTP 503.
"""

from __future__ import annotations

import base64
import io
import json
import re
import sys
from typing import Any

import httpx
import joblib
import numpy as np
from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError

from app.core.config import settings

if str(settings.ML_DIR) not in sys.path:
    sys.path.insert(0, str(settings.ML_DIR))

from leaf_features import extract_leaf_features, leaf_greenness_score  # noqa: E402

DISEASE_SYSTEM_PROMPT = """You are an expert agricultural plant pathologist assisting farmers in AgriSathi.
Analyze the uploaded plant/leaf photo carefully.
Respond ONLY with a valid JSON object matching this exact schema (no markdown fences):
{
  "is_healthy": boolean,
  "condition_name": "Concise disease/pest/deficiency name or 'Healthy Leaf' or 'Not a Plant Image'",
  "severity": "None" | "Low" | "Moderate" | "High" | "Unclear",
  "confidence_note": "Low" | "Moderate" | "High",
  "observed_symptoms": ["bullet 1", "bullet 2"],
  "likely_causes": ["cause 1"],
  "treatment_steps": ["practical organic/cultural/approved treatment step 1", "step 2"],
  "prevention_tips": ["prevention tip 1", "tip 2"]
}
Be honest if the image is blurry, poorly lit, or does not clearly show a plant leaf. Never invent a confident disease if uncertain.
"""

# Curated, accurate agronomic guidance for each class in the real PlantVillage subset
CLASS_KNOWLEDGE: dict[str, dict[str, Any]] = {
    "Tomato___healthy": {
        "is_healthy": True,
        "condition_name": "Healthy Tomato Leaf",
        "severity": "None",
        "observed_symptoms": [
            "Uniform green coloration without necrotic spots or lesions",
            "No visible fungal rings, blight margins, or bacterial specks",
        ],
        "likely_causes": ["Normal healthy foliage condition"],
        "treatment_steps": [
            "No disease treatment is needed.",
            "Continue regular watering at the root zone and balanced nutrition.",
        ],
        "prevention_tips": [
            "Water early in the morning at the base of the plant to keep leaves dry.",
            "Maintain good spacing and remove lower aging leaves touching soil.",
        ],
    },
    "Tomato___Early_blight": {
        "is_healthy": False,
        "condition_name": "Tomato Early Blight (Alternaria solani)",
        "severity": "Moderate",
        "observed_symptoms": [
            "Brown circular spots often showing concentric 'target-board' rings",
            "Yellowing halo surrounding older lesions on lower leaves",
        ],
        "likely_causes": [
            "Fungal pathogen Alternaria solani favored by warm, humid weather and wet foliage",
            "Splashing soil onto lower leaves during overhead watering or rain",
        ],
        "treatment_steps": [
            "Prune and destroy heavily spotted lower leaves away from the field.",
            "Apply neem oil or a KVK-recommended copper/mancozeb/azoxystrobin fungicide following label directions.",
            "Switch strictly to base/drip irrigation.",
        ],
        "prevention_tips": [
            "Practice 2–3 year crop rotation away from tomato, potato, and brinjal.",
            "Mulch soil around plants to stop fungal spores from splashing upward.",
            "Avoid excessive nitrogen which promotes soft susceptible foliage.",
        ],
    },
    "Tomato___Late_blight": {
        "is_healthy": False,
        "condition_name": "Tomato Late Blight (Phytophthora infestans)",
        "severity": "High",
        "observed_symptoms": [
            "Irregular dark water-soaked blotches turning brown-black rapidly",
            "Pale yellow borders and potential white fuzzy growth in high humidity",
        ],
        "likely_causes": [
            "Oomycete pathogen Phytophthora infestans thriving in cool, wet, humid spells",
            "Wind-blown spores spreading quickly between tomato and potato crops",
        ],
        "treatment_steps": [
            "Immediately isolate and remove severely blighted foliage or whole plants.",
            "Consult your nearest KVK or agriculture officer for urgent approved protective/systemic fungicide sprays.",
            "Stop overhead irrigation immediately and improve canopy airflow.",
        ],
        "prevention_tips": [
            "Plant certified disease-free seedlings and resistant varieties.",
            "Avoid planting tomatoes directly next to potatoes during cool rainy months.",
        ],
    },
    "Tomato___Bacterial_spot": {
        "is_healthy": False,
        "condition_name": "Tomato Bacterial Spot (Xanthomonas spp.)",
        "severity": "Moderate",
        "observed_symptoms": [
            "Small dark-brown water-soaked specks/spots scattered across the leaf",
            "Yellowing around clustered spots and possible leaf edge drying",
        ],
        "likely_causes": [
            "Bacteria spread by infected seeds, rain splash, wind, and handling wet plants",
            "Warm temperatures combined with prolonged leaf wetness",
        ],
        "treatment_steps": [
            "Avoid touching or pruning plants when leaves are wet.",
            "Remove severely infected leaves and clear fallen plant debris.",
            "Copper-based bactericides/fungicides (as approved locally) help slow spread; confirm dosage with KVK.",
        ],
        "prevention_tips": [
            "Use certified pathogen-free seed and rotate out of solanaceous crops for 2+ years.",
            "Sanitize pruning tools between rows and use drip irrigation.",
        ],
    },
    "Potato___healthy": {
        "is_healthy": True,
        "condition_name": "Healthy Potato Leaf",
        "severity": "None",
        "observed_symptoms": [
            "Rich green foliage free of concentric blight rings or water-soaked blotches",
        ],
        "likely_causes": ["Normal healthy foliage condition"],
        "treatment_steps": [
            "No treatment required. Continue routine scouting and hilling.",
        ],
        "prevention_tips": [
            "Monitor lower leaves weekly during cool humid weather for early blight spots.",
            "Ensure well-drained ridges to prevent tuber and root stress.",
        ],
    },
    "Potato___Early_blight": {
        "is_healthy": False,
        "condition_name": "Potato Early Blight (Alternaria solani)",
        "severity": "Moderate",
        "observed_symptoms": [
            "Dark brown necrotic lesions often starting on older lower leaves",
            "Yellowing around expanding dry spots",
        ],
        "likely_causes": [
            "Fungal infection favored by warm days, heavy dew, and nutrient-stressed plants",
        ],
        "treatment_steps": [
            "Remove heavily affected lower leaves and improve airflow.",
            "Ensure balanced potassium and nitrogen nutrition so foliage resists infection.",
            "Apply recommended protective fungicide (e.g., copper/mancozeb) per local agricultural guidance.",
        ],
        "prevention_tips": [
            "Use certified seed tubers and rotate away from tomato/brinjal/potato.",
            "Avoid late-evening overhead watering.",
        ],
    },
    "Potato___Late_blight": {
        "is_healthy": False,
        "condition_name": "Potato Late Blight (Phytophthora infestans)",
        "severity": "High",
        "observed_symptoms": [
            "Large dark brown/black irregular lesions spreading fast from leaf margins",
            "Pale green/yellow border around wet-looking spots",
        ],
        "likely_causes": [
            "Aggressive oomycete pathogen thriving in cool, overcast, high-humidity weather",
        ],
        "treatment_steps": [
            "Act promptly: remove badly infected leaves/stems and do not compost them.",
            "Seek immediate KVK advice for an approved late-blight spray schedule.",
            "Inspect tubers at harvest and keep soil ridges well-covered.",
        ],
        "prevention_tips": [
            "Plant blight-tolerant varieties and destroy volunteer potato tubers.",
            "Watch weather forecasts for prolonged high humidity (>80%) alerts.",
        ],
    },
    "Corn_(maize)___healthy": {
        "is_healthy": True,
        "condition_name": "Healthy Maize (Corn) Leaf",
        "severity": "None",
        "observed_symptoms": [
            "Clean green elongated blade with no rust pustules or necrotic streaks",
        ],
        "likely_causes": ["Normal healthy foliage condition"],
        "treatment_steps": [
            "No treatment needed. Continue balanced NPK management and whorl scouting for Fall Armyworm.",
        ],
        "prevention_tips": [
            "Maintain recommended spacing and balanced potassium nutrition.",
        ],
    },
    "Corn_(maize)___Common_rust_": {
        "is_healthy": False,
        "condition_name": "Maize Common Rust (Puccinia sorghi)",
        "severity": "Moderate",
        "observed_symptoms": [
            "Reddish-brown to cinnamon powdery pustules scattered along leaf surfaces",
            "Possible chlorotic yellowing surrounding dense pustule clusters",
        ],
        "likely_causes": [
            "Airborne rust fungus favored by cool temperatures (16–23°C) and high humidity/dew",
        ],
        "treatment_steps": [
            "Scout fields regularly — light late-season rust often does not require heavy sprays.",
            "For severe early infection on susceptible hybrids, consult KVK for an approved triazole/strobilurin fungicide.",
        ],
        "prevention_tips": [
            "Choose rust-resistant maize hybrids for future seasons.",
            "Practice field sanitation and balanced crop rotation.",
        ],
    },
}

_LOCAL_BUNDLE: dict[str, Any] | None = None
_LOCAL_METRICS: dict[str, Any] | None = None


def _is_local_model_ready() -> bool:
    return settings.DISEASE_MODEL_PATH.exists() and settings.DISEASE_METRICS_PATH.exists()


def _load_local_model() -> tuple[dict[str, Any], dict[str, Any]]:
    global _LOCAL_BUNDLE, _LOCAL_METRICS
    if _LOCAL_BUNDLE is None:
        _LOCAL_BUNDLE = joblib.load(settings.DISEASE_MODEL_PATH)
    if _LOCAL_METRICS is None:
        _LOCAL_METRICS = json.loads(settings.DISEASE_METRICS_PATH.read_text(encoding="utf-8"))
    return _LOCAL_BUNDLE, _LOCAL_METRICS


def _friendly_class_name(cls: str) -> str:
    return cls.replace("___", " — ").replace("_", " ").strip()


def get_disease_status() -> dict[str, Any]:
    provider = settings.active_ai_provider()
    if provider == "gemini":
        return {
            "configured": True,
            "provider": "Google Gemini Vision",
            "model": settings.GEMINI_MODEL,
            "message": "Real multimodal Vision AI is connected and ready for all crops.",
        }
    if provider == "openai":
        return {
            "configured": True,
            "provider": "OpenAI Vision",
            "model": settings.OPENAI_MODEL,
            "message": "Real multimodal Vision AI is connected and ready for all crops.",
        }
    if _is_local_model_ready():
        _, metrics = _load_local_model()
        acc = round(float(metrics.get("test_accuracy", 0.0)) * 100, 1)
        model_name = metrics.get("selected_model", "Scikit-learn")
        return {
            "configured": True,
            "provider": f"Local ML ({model_name} • PlantVillage)",
            "model": f"{metrics.get('num_classes', 9)} classes • {acc}% test acc.",
            "message": (
                "Offline Scikit-learn leaf classifier is active (trained on real PlantVillage images: "
                "Tomato, Potato & Maize). For any other crop or deeper pathology analysis, "
                "optionally add GEMINI_API_KEY or OPENAI_API_KEY in backend/.env."
            ),
        }
    return {
        "configured": False,
        "provider": None,
        "model": None,
        "message": (
            "No vision API key or local disease model found. Either run "
            "`python ml/train_disease_model.py` or add GEMINI_API_KEY / OPENAI_API_KEY to backend/.env."
        ),
    }


def validate_image_bytes(raw_bytes: bytes) -> Image.Image:
    """Verify image integrity with Pillow and return a normalized RGB PIL Image."""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds the {settings.MAX_UPLOAD_MB} MB limit.",
        )
    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            probe.verify()
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        img.load()
        return img
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a valid JPG, PNG, or WebP leaf image.",
        ) from exc


def _encode_jpeg_b64(img: Image.Image) -> str:
    rgb = img.copy()
    rgb.thumbnail((1024, 1024))
    buffer = io.BytesIO()
    rgb.save(buffer, format="JPEG", quality=88)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Vision API did not return a JSON object.")
    return json.loads(cleaned[start : end + 1])


def _normalize_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _predict_local_ml(img: Image.Image, crop_name: str | None = None) -> dict[str, Any]:
    bundle, metrics = _load_local_model()
    model = bundle["model"]
    model_name = str(bundle.get("model_name", "Scikit-learn"))
    test_acc = round(float(metrics.get("test_accuracy", 0.0)) * 100, 1)

    greenness = leaf_greenness_score(img)
    feat = extract_leaf_features(img).reshape(1, -1)

    # Reject clearly non-foliage photos honestly
    if greenness < 0.06:
        return {
            "provider": f"Local ML ({model_name} • {test_acc}% test acc.)",
            "is_healthy": False,
            "condition_name": "Unclear / Not a Plant Leaf Image",
            "severity": "Unclear",
            "confidence_note": "Low",
            "observed_symptoms": [
                f"Detected very low plant/foliage color presence ({greenness * 100:.1f}%).",
            ],
            "likely_causes": [
                "The uploaded photo may not show a close-up plant leaf, or lighting/background dominates the frame.",
            ],
            "treatment_steps": [
                "Retake a clear, close-up photo of a single leaf against a plain background in natural daylight.",
            ],
            "prevention_tips": [
                "Local offline ML currently covers Tomato, Potato, and Maize (Corn) leaf classes.",
            ],
            "disclaimer": (
                "Offline Scikit-learn visual screening on PlantVillage classes (Tomato, Potato, Maize). "
                "Add GEMINI_API_KEY or OPENAI_API_KEY in backend/.env for open-ended multi-crop AI diagnosis."
            ),
        }

    probs = model.predict_proba(feat)[0]
    labels = list(model.classes_)
    ranked = sorted(zip(labels, probs), key=lambda x: float(x[1]), reverse=True)

    # Softly prioritize matching crop if the farmer explicitly typed tomato/potato/maize
    selected_label, selected_prob = ranked[0]
    if crop_name and crop_name.strip():
        hint = crop_name.strip().lower()
        hint_key = "corn" if "maize" in hint or "corn" in hint else ("tomato" if "tomato" in hint else ("potato" if "potato" in hint else ""))
        if hint_key:
            crop_matches = [(l, p) for l, p in ranked if hint_key in l.lower()]
            if crop_matches:
                selected_label, selected_prob = crop_matches[0]

    prob_pct = round(float(selected_prob) * 100, 1)
    confidence_note = "High" if prob_pct >= 65 else ("Moderate" if prob_pct >= 40 else "Low")
    top_3 = ", ".join(f"{_friendly_class_name(l)} ({float(p) * 100:.1f}%)" for l, p in ranked[:3])

    info = CLASS_KNOWLEDGE.get(selected_label, {})
    observed = list(info.get("observed_symptoms", []))
    observed.append(f"Top model matches: {top_3}")

    return {
        "provider": f"Local ML ({model_name} • {test_acc}% test acc.)",
        "is_healthy": bool(info.get("is_healthy", False)),
        "condition_name": str(info.get("condition_name", _friendly_class_name(selected_label))),
        "severity": str(info.get("severity", "Unclear")),
        "confidence_note": f"{confidence_note} ({prob_pct}%)",
        "observed_symptoms": observed,
        "likely_causes": list(info.get("likely_causes", ["Matched PlantVillage visual pattern."])),
        "treatment_steps": list(info.get("treatment_steps", ["Consult your local KVK for exact treatment."])),
        "prevention_tips": list(info.get("prevention_tips", ["Practice crop rotation and clean field hygiene."])),
        "disclaimer": (
            "Result from AgriSathi's local Scikit-learn classifier trained on real PlantVillage leaf images "
            "(supports Tomato, Potato & Maize classes). Always confirm severe infections or chemical dosages "
            "with your local Krishi Vigyan Kendra (KVK). Add GEMINI_API_KEY in backend/.env for all crops."
        ),
    }


async def analyze_plant_image(
    raw_bytes: bytes,
    content_type: str | None,  # noqa: ARG001
    crop_name: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    img = validate_image_bytes(raw_bytes)
    provider = settings.active_ai_provider()

    # Use local real Scikit-learn PlantVillage classifier when no cloud Vision API key is set
    if not provider:
        if _is_local_model_ready():
            return _predict_local_ml(img, crop_name=crop_name)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "No Vision AI API key or local disease model is available. "
                "Run `python ml/train_disease_model.py` or add GEMINI_API_KEY / OPENAI_API_KEY to backend/.env."
            ),
        )

    b64_image = _encode_jpeg_b64(img)
    mime = "image/jpeg"
    user_prompt = "Examine this plant image for any disease, pest damage, or nutrient deficiency."
    if crop_name and crop_name.strip():
        user_prompt += f" Farmer reports crop type: {crop_name.strip()}."
    if notes and notes.strip():
        user_prompt += f" Farmer notes: {notes.strip()}."

    timeout = httpx.Timeout(30.0, connect=8.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            if provider == "gemini":
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{settings.GEMINI_MODEL}:generateContent"
                )
                body = {
                    "system_instruction": {"parts": [{"text": DISEASE_SYSTEM_PROMPT}]},
                    "contents": [
                        {
                            "role": "user",
                            "parts": [
                                {"text": user_prompt},
                                {"inline_data": {"mime_type": mime, "data": b64_image}},
                            ],
                        }
                    ],
                    "generationConfig": {"temperature": 0.2},
                }
                resp = await client.post(url, params={"key": settings.GEMINI_API_KEY}, json=body)
                resp.raise_for_status()
                data = resp.json()
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                provider_label = f"Gemini ({settings.GEMINI_MODEL})"
            else:
                body = {
                    "model": settings.OPENAI_MODEL,
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": DISEASE_SYSTEM_PROMPT},
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": user_prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:{mime};base64,{b64_image}"},
                                },
                            ],
                        },
                    ],
                }
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json=body,
                )
                resp.raise_for_status()
                data = resp.json()
                raw_text = data["choices"][0]["message"]["content"]
                provider_label = f"OpenAI ({settings.OPENAI_MODEL})"

        parsed = _extract_json_object(raw_text)
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Vision AI provider returned an error (HTTP {exc.response.status_code}). Check your API key and quota.",
        ) from exc
    except (httpx.HTTPError, KeyError, IndexError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not complete real plant image analysis: {exc}",
        ) from exc

    return {
        "provider": provider_label,
        "is_healthy": bool(parsed.get("is_healthy", False)),
        "condition_name": str(parsed.get("condition_name") or "Unclear Condition").strip(),
        "severity": str(parsed.get("severity") or "Unclear").strip(),
        "confidence_note": str(parsed.get("confidence_note") or "Low").strip(),
        "observed_symptoms": _normalize_list(parsed.get("observed_symptoms")),
        "likely_causes": _normalize_list(parsed.get("likely_causes")),
        "treatment_steps": _normalize_list(parsed.get("treatment_steps")),
        "prevention_tips": _normalize_list(parsed.get("prevention_tips")),
        "disclaimer": (
            "AI-assisted visual screening only. Confirm severe infections or chemical dosages "
            "with your local Krishi Vigyan Kendra (KVK) or agricultural extension officer."
        ),
    }
