"""
Module 8: AI Farming Assistant Service.
Supports TWO honest, transparent modes:
1. Live Cloud LLM (Google Gemini or OpenAI) when GEMINI_API_KEY or OPENAI_API_KEY
   is configured in backend/.env.
2. Local Offline Knowledge Retrieval (Scikit-learn TF-IDF + cosine similarity)
   strictly over AgriSathi's verified SQLite database (crops, fertilizers,
   government schemes, and PlantVillage disease guides). Clearly labeled as
   "Local Knowledge Search (TF-IDF)" — never pretends to be a cloud LLM and
   never fabricates unverified facts.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import HTTPException, status
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import CropGuide, Farmer, Fertilizer, Scheme
from app.services.disease_service import CLASS_KNOWLEDGE

ASSISTANT_SYSTEM_PROMPT = """You are AgriSathi Assistant, a helpful, practical, and scientifically accurate smart agriculture advisor for Indian farmers.
Guidelines:
- Give clear, structured, beginner-friendly advice using short paragraphs or bullet points.
- Cover crop selection, soil health, balanced fertilization, irrigation, integrated pest management, weather precautions, and relevant government schemes.
- Never invent specific local market prices or guarantee yields.
- Remind farmers to verify chemical dosages with soil tests, product labels, or their nearest Krishi Vigyan Kendra (KVK) when appropriate.
- Politely steer unrelated non-agriculture questions back to farming.
"""

# In-memory TF-IDF index built from the live SQLite database records
_KB_DOCS: list[dict[str, str]] = []
_KB_VECTORIZER: TfidfVectorizer | None = None
_KB_MATRIX = None
_KB_SIGNATURE: tuple[int, int, int, int] | None = None


def _build_local_kb(db: Session) -> None:
    global _KB_DOCS, _KB_VECTORIZER, _KB_MATRIX, _KB_SIGNATURE

    crops = db.query(CropGuide).all()
    ferts = db.query(Fertilizer).all()
    schemes = db.query(Scheme).all()
    signature = (len(crops), len(ferts), len(schemes), len(CLASS_KNOWLEDGE))

    if _KB_VECTORIZER is not None and _KB_MATRIX is not None and _KB_SIGNATURE == signature:
        return

    docs: list[dict[str, str]] = []

    for c in crops:
        search_text = (
            f"{c.name} {c.slug} {c.scientific_name} {c.category} {c.season} "
            f"soil {c.soil_type} ph {c.ideal_ph} temperature {c.temperature_range} "
            f"rainfall {c.rainfall_range} water {c.water_requirement} sowing "
            f"{c.sowing_method} fertilizer nitrogen phosphorus potassium {c.fertilizer_plan} "
            f"irrigation {c.irrigation_schedule} pest disease {c.pest_management} "
            f"harvest yield {c.harvesting_tips} {c.summary}"
        )
        answer = (
            f"Crop Guide: {c.name} ({c.scientific_name}) — {c.season} {c.category}\n"
            f"• Soil & Climate: {c.soil_type} | Ideal pH: {c.ideal_ph} | Temp: {c.temperature_range} | Water: {c.water_requirement}\n"
            f"• Sowing: {c.sowing_method}\n"
            f"• Fertilizer Plan: {c.fertilizer_plan}\n"
            f"• Irrigation: {c.irrigation_schedule}\n"
            f"• Pest Management: {c.pest_management}\n"
            f"• Harvesting & Yield: {c.harvesting_tips} (Expected: {c.expected_yield})"
        )
        docs.append({"title": c.name, "type": "Crop Guide", "search_text": search_text, "answer": answer})

    for f in ferts:
        kind = "Organic/Bio" if f.is_organic else "Inorganic/Micronutrient"
        search_text = (
            f"{f.name} fertilizer {f.category} {kind} npk {f.npk_ratio} "
            f"nutrient {f.primary_nutrient} crops {f.suitable_crops} dosage "
            f"{f.recommended_dosage} timing {f.application_timing} benefits "
            f"{f.benefits} precautions {f.precautions} soil {f.soil_suitability}"
        )
        answer = (
            f"Fertilizer Guide: {f.name} ({f.category}, NPK: {f.npk_ratio})\n"
            f"• Primary Nutrient: {f.primary_nutrient}\n"
            f"• Suitable Crops: {f.suitable_crops}\n"
            f"• Typical Dosage: {f.recommended_dosage}\n"
            f"• Application Timing: {f.application_timing}\n"
            f"• Benefits: {f.benefits}\n"
            f"• Precautions: {f.precautions}"
        )
        docs.append({"title": f.name, "type": "Fertilizer", "search_text": search_text, "answer": answer})

    for s in schemes:
        search_text = (
            f"{s.title} {s.code} scheme government subsidy loan insurance {s.category} "
            f"{s.level} {s.ministry} {s.summary} {s.benefits} {s.eligibility} "
            f"documents {s.documents_required} apply {s.how_to_apply}"
        )
        answer = (
            f"Government Scheme: {s.title} ({s.code})\n"
            f"• Category: {s.category} ({s.level}) — {s.ministry}\n"
            f"• Benefits: {s.benefits}\n"
            f"• Eligibility: {s.eligibility}\n"
            f"• Documents Required: {s.documents_required}\n"
            f"• How to Apply: {s.how_to_apply}\n"
            f"• Official Portal: {s.official_url}"
        )
        docs.append({"title": s.title, "type": "Scheme", "search_text": search_text, "answer": answer})

    for cls_key, info in CLASS_KNOWLEDGE.items():
        if info.get("is_healthy"):
            continue
        cond = str(info["condition_name"])
        symptoms = " ".join(info.get("observed_symptoms", []))
        causes = " ".join(info.get("likely_causes", []))
        treat = "; ".join(info.get("treatment_steps", []))
        prev = "; ".join(info.get("prevention_tips", []))
        search_text = f"{cls_key.replace('_', ' ')} {cond} disease leaf spot blight rust {symptoms} {causes} {treat} {prev}"
        answer = (
            f"Disease Guide: {cond} (Severity: {info.get('severity', 'Moderate')})\n"
            f"• Symptoms: {'; '.join(info.get('observed_symptoms', []))}\n"
            f"• Treatment Steps: {treat}\n"
            f"• Prevention: {prev}"
        )
        docs.append({"title": cond, "type": "Disease Guide", "search_text": search_text, "answer": answer})

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform([d["search_text"] for d in docs])

    _KB_DOCS = docs
    _KB_VECTORIZER = vectorizer
    _KB_MATRIX = matrix
    _KB_SIGNATURE = signature


def _answer_from_local_kb(db: Session, farmer: Farmer, user_message: str) -> tuple[str, str]:
    _build_local_kb(db)
    assert _KB_VECTORIZER is not None and _KB_MATRIX is not None

    query_vec = _KB_VECTORIZER.transform([user_message])
    scores = cosine_similarity(query_vec, _KB_MATRIX).flatten()
    ranked_idx = scores.argsort()[::-1]

    matches = [(int(i), float(scores[i])) for i in ranked_idx[:2] if float(scores[i]) >= 0.08]
    provider_label = "Local Knowledge Search (TF-IDF)"

    if not matches:
        return (
            "I could not find a strong match for that question in AgriSathi's offline knowledge base "
            "(24 crop guides, 11 fertilizers, 8 government schemes, and PlantVillage disease guides).\n\n"
            "Try asking about a specific crop (e.g., wheat irrigation, maize fall armyworm, rice fertilizer), "
            "a fertilizer (e.g., Urea, DAP, Vermicompost, Rhizobium), a disease (e.g., tomato early blight), "
            "or a government scheme (e.g., PM-KISAN, PMFBY, KCC).\n\n"
            "For open-ended AI answers on any topic, add GEMINI_API_KEY or OPENAI_API_KEY in backend/.env.",
            provider_label,
        )

    parts = [
        "Retrieved directly from AgriSathi's verified offline agriculture database "
        "(add GEMINI_API_KEY or OPENAI_API_KEY in backend/.env for live generative AI):"
    ]
    for idx, score in matches:
        doc = _KB_DOCS[idx]
        parts.append(f"\n[{doc['type']} • Match score: {score * 100:.0f}%]\n{doc['answer']}")

    if farmer.primary_soil_type:
        parts.append(
            f"\nNote for your profile ({farmer.primary_soil_type} soil): Verify exact chemical dosages with a Soil Health Card or local KVK."
        )
    return "\n".join(parts), provider_label


def get_assistant_status() -> dict[str, Any]:
    provider = settings.active_ai_provider()
    if provider == "gemini":
        return {
            "configured": True,
            "provider": "Google Gemini",
            "model": settings.GEMINI_MODEL,
            "message": "Live AI Farming Assistant is connected and ready.",
        }
    if provider == "openai":
        return {
            "configured": True,
            "provider": "OpenAI",
            "model": settings.OPENAI_MODEL,
            "message": "Live AI Farming Assistant is connected and ready.",
        }
    return {
        "configured": True,
        "provider": "Local Knowledge Search (Scikit-learn TF-IDF)",
        "model": "Offline verified DB retrieval",
        "message": (
            "Offline TF-IDF search is active over AgriSathi's verified crops, fertilizers, "
            "schemes, and disease guides. Add GEMINI_API_KEY or OPENAI_API_KEY in backend/.env "
            "to enable live generative AI chat."
        ),
    }


def _build_context_note(farmer: Farmer) -> str:
    details = []
    if farmer.state:
        details.append(f"State: {farmer.state}")
    if farmer.district:
        details.append(f"District: {farmer.district}")
    if farmer.farm_size_acres is not None:
        details.append(f"Farm size: {farmer.farm_size_acres} acres")
    if farmer.primary_soil_type:
        details.append(f"Soil type: {farmer.primary_soil_type}")
    if farmer.preferred_language:
        details.append(f"Preferred language: {farmer.preferred_language}")
    if not details:
        return ASSISTANT_SYSTEM_PROMPT
    return f"{ASSISTANT_SYSTEM_PROMPT}\nFarmer Profile Context: {', '.join(details)}."


async def generate_assistant_reply(
    farmer: Farmer,
    history: list[dict[str, str]],
    user_message: str,
    db: Session | None = None,
) -> tuple[str, str]:
    """Use live Gemini/OpenAI when configured; otherwise use real TF-IDF retrieval over SQLite."""
    provider = settings.active_ai_provider()
    if not provider:
        if db is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No LLM API key configured and database session unavailable for local retrieval.",
            )
        return _answer_from_local_kb(db, farmer, user_message)

    system_prompt = _build_context_note(farmer)
    timeout = httpx.Timeout(30.0, connect=8.0)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            if provider == "gemini":
                contents = []
                for msg in history[-10:]:
                    role = "user" if msg["role"] == "user" else "model"
                    contents.append({"role": role, "parts": [{"text": msg["content"]}]})
                contents.append({"role": "user", "parts": [{"text": user_message}]})

                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{settings.GEMINI_MODEL}:generateContent"
                )
                body = {
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": contents,
                    "generationConfig": {"temperature": 0.4, "maxOutputTokens": 900},
                }
                resp = await client.post(url, params={"key": settings.GEMINI_API_KEY}, json=body)
                resp.raise_for_status()
                data = resp.json()
                reply = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                return reply, f"Gemini ({settings.GEMINI_MODEL})"
            else:
                messages = [{"role": "system", "content": system_prompt}]
                for msg in history[-10:]:
                    role = "user" if msg["role"] == "user" else "assistant"
                    messages.append({"role": role, "content": msg["content"]})
                messages.append({"role": "user", "content": user_message})

                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "temperature": 0.4,
                        "max_tokens": 900,
                        "messages": messages,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                reply = data["choices"][0]["message"]["content"].strip()
                return reply, f"OpenAI ({settings.OPENAI_MODEL})"
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI provider returned HTTP {exc.response.status_code}. Check your API key and quota.",
        ) from exc
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to contact the AI service: {exc}",
        ) from exc
