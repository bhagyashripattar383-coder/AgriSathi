# AgriSathi – Smart Agriculture Support System

An original full-stack college mini-project built with **HTML, CSS, JavaScript, Bootstrap 5, FastAPI, SQLite, SQLAlchemy, and Scikit-learn**.

AgriSathi provides farmers with a clean green-and-white web platform combining machine-learning crop recommendations, live weather advisories, cultivation & fertilizer libraries, AI-assisted leaf screening, an AI farming advisor, and verified Indian government agricultural schemes.

---

## Features (9 Modules)

1. **Farmer Registration & Login** — Secure signup, login, and editable farm profiles using `bcrypt` password hashing and signed JWT Bearer tokens.
2. **Farmer Dashboard** — Personalized farm summary, KPI counters, recent ML predictions, recent disease checks, and live service-readiness status.
3. **Crop Recommendation (ML)** — Trained Scikit-learn model on the real 2,200-row, 22-crop soil & climate dataset (`N, P, K, temperature, humidity, ph, rainfall`) with probability bars, model comparison metrics, and saved farmer history.
4. **Crop Information & Cultivation Guidance** — Searchable, filterable reference for 24 crops covering sowing, NPK plans, irrigation schedules, pest care, harvesting, and expected yield.
5. **Fertilizer Information** — NPK ratios, suitable crops, dosages, application timing, safety precautions, and organic/bio-fertilizer filtering.
6. **Weather Information** — Real live weather & 7-day forecast using **Open-Meteo** by default (no API key required) or **OpenWeatherMap** via `.env`, plus weather-derived farming advisories.
7. **Plant Disease Detection** — Upload leaf photos (`JPG`/`PNG`/`WebP`, validated with Pillow). Works **offline out of the box** using a real Scikit-learn **Extra Trees** classifier trained on 405 real **PlantVillage** leaf images (9 classes across Tomato, Potato & Maize, **88.89% test accuracy**), and automatically upgrades to **Gemini / OpenAI Vision** when an API key is added to `backend/.env`. Never returns fake results.
8. **AI Farming Assistant** — Conversational agriculture advisor. Works **offline out of the box** via Scikit-learn **TF-IDF cosine-similarity retrieval** over AgriSathi's verified SQLite database (24 crops, 11 fertilizers, 8 schemes & PlantVillage disease guides), and automatically upgrades to **Google Gemini / OpenAI** generative chat when an API key is added to `backend/.env`. Never returns fake canned LLM answers.
9. **Government Agricultural Schemes** — Searchable directory of major schemes (`PM-KISAN`, `PMFBY`, `KCC`, `SHC`, `PMKSY`, `e-NAM`, `PKVY`, `PM-KUSUM`) with benefits, eligibility, documents, and official links.

---

## Project Folder Structure

```text
agrisathi/
├── .env.example                    # Environment variable template
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt            # Python dependencies
│   ├── app/
│   │   ├── main.py                 # FastAPI entry point, CORS, DB startup seeding
│   │   ├── core/
│   │   │   ├── config.py           # .env loader & app settings
│   │   │   └── security.py         # bcrypt hashing & JWT auth dependency
│   │   ├── db/
│   │   │   ├── database.py         # SQLite engine & SQLAlchemy session
│   │   │   ├── models.py           # ORM models
│   │   │   └── seed.py             # Seeds crops, fertilizers & govt schemes
│   │   ├── schemas/                # Pydantic validation schemas
│   │   ├── services/               # ML, Weather, Disease Vision & AI Assistant services
│   │   └── routers/                # 9 REST API routers
│   ├── ml/
│   │   ├── data/
│   │   │   └── crop_recommendation.csv
│   │   ├── artifacts/              # Trained joblib model & metrics JSON
│   │   └── train_crop_model.py     # Reproducible model training & evaluation script
│   └── tests/
│       └── test_api.py             # Automated pytest verification suite
└── frontend/
    ├── index.html                  # Landing page
    ├── login.html                  # Farmer login
    ├── register.html               # Farmer registration
    ├── dashboard.html              # Farmer dashboard
    ├── crop-recommend.html         # ML crop recommendation
    ├── crops.html                  # Crop guides
    ├── fertilizers.html            # Fertilizer library
    ├── weather.html                # Live weather
    ├── disease-detection.html      # Plant disease detection
    ├── assistant.html              # AI farming assistant
    ├── schemes.html                # Government schemes
    └── assets/
        ├── css/styles.css          # Original green & white responsive theme
        ├── js/                     # Modular Fetch API controllers
        └── img/agrisathi-logo.svg  # Original AgriSathi brand emblem
```

---

## Prerequisites

- **Python 3.10+** (tested on Python 3.12)
- Modern web browser (Chrome, Edge, Firefox)
- Internet connection (for live weather API, Bootstrap CDN, and optional Gemini/OpenAI APIs)

---

## Setup & Installation

### 1. Create a Virtual Environment & Install Backend Dependencies

Open a terminal inside the project root (`agrisathi/`):

```powershell
# Using uv (recommended, faster)
uv venv backend\.venv --python 3.12
uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt

# OR using standard Python venv + pip
python -m venv backend\.venv
backend\.venv\Scripts\activate
pip install -r backend\requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `backend/.env`:

```powershell
copy .env.example backend\.env
```

Edit `backend/.env`:
- Generate a secure `SECRET_KEY`:
  ```powershell
  backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
  ```
- **Weather:** Works immediately using `WEATHER_PROVIDER=open-meteo` (free live API, no key needed). To use OpenWeatherMap instead, set `WEATHER_PROVIDER=openweathermap` and add your `OPENWEATHER_API_KEY`.
- **AI Assistant & Plant Disease Detection:** Add either `GEMINI_API_KEY` (from Google AI Studio) or `OPENAI_API_KEY` (from OpenAI Platform). If no key is set, both modules cleanly display a setup notice and return HTTP `503` instead of fake results.

> **Never commit `backend/.env` to GitHub.** It is already ignored by `.gitignore`.

### 3. Train the Crop Recommendation ML Model

The real dataset is already located at `backend/ml/data/crop_recommendation.csv` (2,200 rows, 22 crops). To retrain and evaluate the models:

```powershell
cd backend
.\.venv\Scripts\python.exe ml\train_crop_model.py
```

Recorded evaluation results from training run:

| Algorithm | 5-Fold CV Accuracy | Test Accuracy | Macro F1 |
| --- | :---: | :---: | :---: |
| Decision Tree | 98.41% (±0.73%) | 98.18% | 98.17% |
| **Gaussian Naive Bayes (Selected)** | **99.49% (±0.42%)** | **99.55%** | **99.54%** |
| RBF SVM | 98.18% (±0.82%) | 98.86% | 98.86% |
| Random Forest | 99.43% (±0.48%) | 99.55% | 99.55% |

---

## Running the Application

Run the **backend** and **frontend** separately in two terminals:

### Terminal 1 – FastAPI Backend (`http://127.0.0.1:8000`)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Interactive Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`
- On startup, SQLite (`backend/agrisathi.db`) is automatically created and seeded with crop guides, fertilizers, and government schemes.

### Terminal 2 – Frontend (`http://127.0.0.1:5500`)

```powershell
cd frontend
..\backend\.venv\Scripts\python.exe -m http.server 5500 --bind 127.0.0.1
```

Open **`http://127.0.0.1:5500/index.html`** in your browser.

---

## Running Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

The test suite runs against an isolated temporary SQLite database and verifies registration, duplicate prevention, login, JWT protection, profile update, dashboard summary, ML crop recommendation + validation + history, crop guides, fertilizers, weather validation, honest `503` responses when AI keys are absent, and government schemes.

---

## Main API Endpoints

| Module | Method & Path | Auth | Purpose |
| --- | --- | :---: | --- |
| Auth | `POST /api/auth/register` | No | Create farmer account & return JWT |
| Auth | `POST /api/auth/login` | No | Verify password & return JWT |
| Auth | `GET / PUT /api/auth/me` | Yes | View or update farmer profile |
| Dashboard | `GET /api/dashboard/summary` | Yes | Personalized stats & recent activity |
| Crop ML | `GET /api/crop-recommend/model-info` | No | Trained model metrics & comparison |
| Crop ML | `POST /api/crop-recommend` | Yes | Predict crop from N, P, K, T, H, pH, Rain |
| Crop ML | `GET / DELETE /api/crop-recommend/history` | Yes | Saved predictions |
| Crops | `GET /api/crops`, `GET /api/crops/{slug}` | No | Crop guides with search/season filter |
| Fertilizers | `GET /api/fertilizers`, `GET /api/fertilizers/{id}` | No | Fertilizer & organic reference |
| Weather | `GET /api/weather?city=...` or `?lat=...&lon=...` | No | Live weather, 7-day forecast & advisories |
| Disease | `GET /api/disease/status` | No | Vision API readiness status |
| Disease | `POST /api/disease/analyze`, `GET /api/disease/history` | Yes | Real Vision AI leaf screening |
| Assistant | `GET /api/assistant/status` | No | LLM API readiness status |
| Assistant | `POST /api/assistant/chat`, `GET / DELETE /api/assistant/history` | Yes | Real AI farming chat |
| Schemes | `GET /api/schemes`, `GET /api/schemes/{id}` | No | Government schemes directory |

---

## Transparency & Academic Integrity

- **Original Implementation:** Fresh folder structure, original SVG branding, custom CSS design system, original FastAPI architecture, and modular JS frontend.
- **No Fake Data:** Weather uses live Open-Meteo/OpenWeatherMap endpoints; crop recommendation uses a real trained Scikit-learn model on 2,200 labeled records; AI Assistant and Plant Disease Detection require real API keys in `.env` and clearly report when unconfigured.
- **Agronomy Disclaimer:** Crop, fertilizer, and disease outputs are educational decision-support aids. Always consult a Soil Health Card or local Krishi Vigyan Kendra (KVK) before applying agrochemicals.
