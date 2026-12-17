# Weather-Aware Truck Routing

Full Stack Developer assessment project for **Spotter AI**.

## Features

- **Backend Health Monitoring (`GET /api/health/`):** Live Django REST Framework connectivity verification.
- **Truck Routing Engine (`POST /api/routes/generate/`):** Geocodes origin/destination and generates `driving-hgv` GeoJSON routes via OpenRouteService (HeiGIT API).
- **Weather Checkpoint & Risk Analysis (`POST /api/weather/analyze/`):** Samples checkpoints along the actual GeoJSON route geometry, fetches arrival-matched hourly forecasts from Open-Meteo, and classifies risk as `LOW`, `MEDIUM`, `HIGH`, or `UNKNOWN`.
- **Interactive Route Map & Risk Visualization:** Leaflet + OpenStreetMap corridor map displaying the GeoJSON route, risk-colored sections, origin/destination markers, and clickable weather checkpoint popups.
- **Weather-Aware Route Recommendation Engine (`POST /api/routes/compare/`):** Evaluates actual routes using transparent, non-overlapping scoring (65% Weather Safety / 35% Travel Efficiency), never treating `UNKNOWN` weather as safe and never fabricating alternative routes.
- **Standalone Weather Forecast Dashboard (`GET /api/weather/forecast/`):** Location or coordinate search showing current conditions, 24-hour temperature/wind/precipitation Recharts visualizations, and 7-day daily forecast cards.
- **Driver Safety & Route Assessment PDF (`POST /api/routes/safety-report/`):** Generates a downloadable A4 multi-page PDF report with ReportLab containing route summary, checkpoint weather table, risk advisories, scoring breakdown, and driver safety checklist.

## Project Structure

```text
weather-aware-truck-routing/
├── frontend/                  # React 19 + Vite 7 + Tailwind CSS + React Router + Axios + Leaflet + Recharts
├── backend/                   # Django 6 + DRF + django-cors-headers + requests + ReportLab
│   ├── api/                   # Health-check endpoint
│   ├── routing/               # OpenRouteService routing, route comparison, and PDF report generation
│   └── weather/               # Open-Meteo checkpoint analysis, risk scoring, and forecast endpoint
├── README.md
└── .gitignore
```

## Tech Stack

- **Frontend:** React.js (Vite), JavaScript, Tailwind CSS, React Router, Axios, Leaflet / React-Leaflet, Recharts
- **Backend:** Python Django, Django REST Framework, django-cors-headers, Python `requests`, ReportLab
- **External APIs:** OpenRouteService / HeiGIT Pelias (routing & geocoding), Open-Meteo (live weather & forecasts, no API key required)

## Environment Variables

### Backend (`backend/.env` — copy from `backend/.env.example`)

| Variable | Required | Description |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | Yes (prod) | Django cryptographic secret key (50+ random chars in production) |
| `DJANGO_DEBUG` | No | `True` for local development, `False` for production |
| `DJANGO_ALLOWED_HOSTS` | No | Comma-separated allowed hostnames (default: `localhost,127.0.0.1`) |
| `CORS_ALLOWED_ORIGINS` | No | Comma-separated frontend origins (default: `http://localhost:5173,http://127.0.0.1:5173`) |
| `OPENROUTESERVICE_API_KEY` | Yes | Server-side OpenRouteService API key (never exposed to frontend) |

> **Note:** Open-Meteo (`https://api.open-meteo.com/v1/forecast`) is used for weather forecasts and requires no API key.

### Frontend (`frontend/.env` — copy from `frontend/.env.example`)

| Variable | Required | Description |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | No | Backend API base URL (default: `http://127.0.0.1:8000/api`) |

## Local Setup & Run Instructions

### 1. Backend (Django)

```bash
cd backend
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

python -m pip install -r requirements.txt
copy .env.example .env   # Windows (or: cp .env.example .env)
# Edit backend/.env and set OPENROUTESERVICE_API_KEY

python manage.py migrate
python manage.py runserver
```

- Backend API: `http://127.0.0.1:8000`
- Run backend tests: `python manage.py test routing weather`

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install
copy .env.example .env   # Windows (or: cp .env.example .env)
npm run dev
```

- Frontend App: `http://localhost:5173`
- Production build: `npm run build`
