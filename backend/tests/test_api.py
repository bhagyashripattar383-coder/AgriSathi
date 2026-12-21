"""
Automated end-to-end API tests for all 9 AgriSathi modules.
Run from backend/:
    pytest -v
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use an isolated temporary SQLite database for tests so dev data stays clean
TEST_DB = BACKEND_DIR / "tests" / "test_agrisathi.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"

# Ensure AI keys are unset during honest-503 verification
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("OPENAI_API_KEY", None)

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except OSError:
            pass


def _make_sample_png() -> bytes:
    img = Image.new("RGB", (64, 64), color=(54, 140, 74))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_health(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_full_module_flow(client: TestClient):
    # --- Module 1: Registration, Duplicate Guard, Login, Profile ---
    register_payload = {
        "full_name": "Ramesh Kulkarni",
        "email": "ramesh.kulkarni@gmail.com",
        "phone": "9876543210",
        "password": "Password123",
        "state": "Karnataka",
        "district": "Dharwad",
        "village": "Navalgund",
        "farm_size_acres": 5.5,
        "primary_soil_type": "Black Cotton",
    }
    reg = client.post("/api/auth/register", json=register_payload)
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    assert reg.json()["farmer"]["email"] == "ramesh.kulkarni@gmail.com"

    # Duplicate email must fail with 409
    dup = client.post("/api/auth/register", json=register_payload)
    assert dup.status_code == 409

    # Bad password must fail with 401
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "ramesh.kulkarni@gmail.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    login = client.post(
        "/api/auth/login",
        json={"email": "ramesh.kulkarni@gmail.com", "password": "Password123"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {token}"}

    # Unauthenticated protected route must fail with 401
    assert client.get("/api/auth/me").status_code == 401

    # Profile read & update
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    updated = client.put("/api/auth/me", headers=headers, json={"farm_size_acres": 6.0})
    assert updated.status_code == 200
    assert updated.json()["farm_size_acres"] == 6.0

    # --- Module 2: Dashboard Summary ---
    dash = client.get("/api/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    summary = dash.json()
    assert summary["farmer_name"] == "Ramesh Kulkarni"
    assert summary["model_ready"] is True
    assert summary["total_crops_in_library"] >= 20
    assert summary["total_fertilizers_in_library"] >= 10
    assert summary["total_schemes"] >= 8

    # --- Module 3: Crop Recommendation (Real Scikit-learn Model) ---
    model_info = client.get("/api/crop-recommend/model-info")
    assert model_info.status_code == 200
    assert model_info.json()["dataset_rows"] == 2200
    assert model_info.json()["num_classes"] == 22

    # Typical rice-favoring sample
    pred_res = client.post(
        "/api/crop-recommend",
        headers=headers,
        json={
            "nitrogen": 90,
            "phosphorus": 42,
            "potassium": 43,
            "temperature": 21.0,
            "humidity": 82.0,
            "ph": 6.5,
            "rainfall": 220.0,
        },
    )
    assert pred_res.status_code == 201, pred_res.text
    pred = pred_res.json()
    assert pred["recommended_crop"] == "rice"
    assert len(pred["top_alternatives"]) == 5
    assert pred["crop_guide_slug"] == "rice"

    # Invalid pH rejected by Pydantic validation
    bad_pred = client.post(
        "/api/crop-recommend",
        headers=headers,
        json={
            "nitrogen": 90,
            "phosphorus": 42,
            "potassium": 43,
            "temperature": 21.0,
            "humidity": 82.0,
            "ph": 19.0,
            "rainfall": 220.0,
        },
    )
    assert bad_pred.status_code == 422

    history = client.get("/api/crop-recommend/history", headers=headers)
    assert history.status_code == 200
    assert len(history.json()) == 1

    # Delete history item
    del_res = client.delete(f"/api/crop-recommend/history/{pred['id']}", headers=headers)
    assert del_res.status_code == 204
    assert len(client.get("/api/crop-recommend/history", headers=headers).json()) == 0

    # --- Module 4: Crop Information & Cultivation Guidance ---
    crops = client.get("/api/crops?season=Kharif")
    assert crops.status_code == 200
    assert len(crops.json()) >= 5
    rice = client.get("/api/crops/rice")
    assert rice.status_code == 200
    assert rice.json()["scientific_name"] == "Oryza sativa"
    assert client.get("/api/crops/nonexistent-crop").status_code == 404

    # --- Module 5: Fertilizer Information ---
    ferts = client.get("/api/fertilizers")
    assert ferts.status_code == 200
    assert len(ferts.json()) >= 10
    org = client.get("/api/fertilizers?organic_only=true")
    assert org.status_code == 200
    assert all(item["is_organic"] for item in org.json())

    # --- Module 6: Weather Input Validation ---
    wx_missing = client.get("/api/weather")
    assert wx_missing.status_code == 400

    # --- Module 7: Plant Disease Detection (Real Local PlantVillage ML) ---
    d_status = client.get("/api/disease/status")
    assert d_status.status_code == 200
    assert d_status.json()["configured"] is True
    assert "Local ML" in d_status.json()["provider"]

    d_analyze = client.post(
        "/api/disease/analyze",
        headers=headers,
        files={"image": ("leaf.png", _make_sample_png(), "image/png")},
        data={"crop_name": "Tomato"},
    )
    assert d_analyze.status_code == 201, d_analyze.text
    d_result = d_analyze.json()
    assert d_result["condition_name"]
    assert "Local ML" in d_result["provider"]
    d_hist = client.get("/api/disease/history", headers=headers)
    assert d_hist.status_code == 200
    assert len(d_hist.json()) == 1
    d_detail = client.get(f"/api/disease/history/{d_result['id']}", headers=headers)
    assert d_detail.status_code == 200

    # --- Module 8: AI Farming Assistant (Real Offline TF-IDF Knowledge Retrieval) ---
    a_status = client.get("/api/assistant/status")
    assert a_status.status_code == 200
    assert a_status.json()["configured"] is True
    assert "TF-IDF" in a_status.json()["provider"]

    a_chat = client.post(
        "/api/assistant/chat",
        headers=headers,
        json={"message": "What is the irrigation schedule for wheat?"},
    )
    assert a_chat.status_code == 201, a_chat.text
    assert "Wheat" in a_chat.json()["assistant_message"]["content"]
    assert "TF-IDF" in a_chat.json()["assistant_message"]["provider"]

    a_hist = client.get("/api/assistant/history", headers=headers)
    assert a_hist.status_code == 200
    assert len(a_hist.json()) == 2
    assert client.delete("/api/assistant/history", headers=headers).status_code == 204
    assert client.get("/api/assistant/history", headers=headers).json() == []

    # --- Module 9: Government Agricultural Schemes ---
    schemes = client.get("/api/schemes")
    assert schemes.status_code == 200
    assert len(schemes.json()) >= 8
    pmk = client.get("/api/schemes?search=PM-KISAN")
    assert pmk.status_code == 200
    assert any(s["code"] == "PM-KISAN" for s in pmk.json())
