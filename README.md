# UrbanPulse

Smart-city civic issue reporting. Citizens report potholes, garbage and damaged streetlights with a photo and a map pin; city staff triage them from an admin dashboard. The red-and-black interface is built on OpenStreetMap tiles.

**Stack:** Python 3.10+, Django + Django REST Framework (token auth), PostgreSQL + PostGIS, React 18 (Vite), Leaflet + OpenStreetMap.

## Features

| Feature | Where |
|---|---|
| Citizen registration and login (token auth, password validation, unique email) | `/register`, `/login`, `POST /api/auth/*` |
| Report pothole / garbage / streetlight with photo + coordinates (GPS button or click-to-pin) | `/report`, `POST /api/issues/` |
| Interactive OSM map with status-coloured markers, filters, popups, "I see this too" | `/` |
| Complaint tracking with a status timeline | `/mine` |
| Admin dashboard: stats, manage complaints, change status with a note | `/admin` (staff only) |
| Duplicate detection | PostGIS `ST_DWithin`: same category, still open, within **50 m** returns `409` with the nearby reports; user can support one or force-submit |
| Hotspots | open issues grouped in ~550 m grid cells, 2+ reports; drawn as red zones and listed on the dashboard |
| Analytics | totals, by status/category, 30-day trend, average resolution time |

## Setup

### Quick start with Docker (recommended)

Docker Desktop (or Docker Engine + Compose) is required. From this folder run:

```bash
docker compose up --build
```

Then open `http://localhost:5173`. The API is at `http://localhost:8000/api/` and the Django admin is at `http://localhost:8000/admin/`. The backend waits for PostGIS, applies the bundled migrations, and loads demo data automatically on first start. Stop with `Ctrl+C`; use `docker compose down` to stop containers. Use `docker compose down -v` only if you also want to delete the database and uploaded photos.

The included Compose credentials and Django secret are for local development only. Do not expose this configuration to the public internet.

### Manual setup

#### 1. Database (PostGIS)

```bash
docker compose up -d db
```

No Docker? Install PostgreSQL with PostGIS, then:
`CREATE USER urbanpulse WITH PASSWORD 'urbanpulse' SUPERUSER; CREATE DATABASE urbanpulse OWNER urbanpulse;`
(SUPERUSER lets Django create the `postgis` extension and the test database.)

#### 2. Backend

Django's GeoDjango needs the GDAL and GEOS system libraries
(macOS: `brew install gdal geos`, Ubuntu/Debian: `sudo apt install gdal-bin libgdal-dev libgeos-dev`, Windows: use OSGeo4W or WSL).

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data                               # demo users + ~56 issues around Chennai
python manage.py runserver                               # http://localhost:8000
```

Database settings come from env vars (`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`); the defaults match `docker-compose.yml`.

#### 3. Frontend

```bash
cd frontend
npm install
npm run dev                                              # http://localhost:5173
```

Vite proxies `/api` and `/media` to the backend at `http://localhost:8000` (override with `VITE_BACKEND`).

### Demo accounts (from `seed_data`)

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin12345` |
| Citizen | `asha` (also `ravi`, `meera`, `karthik`) | `citizen12345` |

`python manage.py seed_data --reset` reloads the sample issues. The Django admin is at `http://localhost:8000/admin/`.

## Tests

The initial database migration is included. Run tests against a working PostGIS database:

```bash
cd backend
python manage.py test
```

Covers registration/login validation, auth requirements, photo and coordinate validation, duplicate detection (near, far, other category, forced), upvotes, admin-only status changes, filters, analytics and hotspots. For the React production build, run `npm run build` from `frontend/`. See [VERIFICATION.md](VERIFICATION.md) for exactly what has and has not been executed; the backend tests, migrations against PostGIS and the real `npm run build` still need to be run on a machine with Docker and internet access. The Postgres user needs permission to create a test database.

## API

| Method | Path | Access | Notes |
|---|---|---|---|
| POST | `/api/auth/register/` | public | `username, email, password` returns `{token, user}` |
| POST | `/api/auth/login/` | public | returns `{token, user}`; send `Authorization: Token <token>` |
| GET | `/api/auth/me/` | user | |
| GET | `/api/issues/` | public | filters: `category`, `status`, `mine=1` |
| POST | `/api/issues/` | user | multipart: `category, title, description, address?, latitude, longitude, photo?, force?` |
| GET | `/api/issues/{id}/` | public | includes status `updates` |
| POST | `/api/issues/{id}/upvote/` | user | "I see this too" |
| POST | `/api/issues/{id}/status/` | admin | `status` (reported, in_progress, resolved, rejected), `note?` |
| GET | `/api/hotspots/` | public | |
| GET | `/api/analytics/` | admin | |

Validation: title 5+ chars, description 10+ chars, category and status from fixed choices, latitude -90..90, longitude -180..180, photos must be real images up to 5 MB, passwords 8+ chars and not common.

## Project layout

```
backend/
  urbanpulse/        settings, urls
  issues/            models (Issue, StatusUpdate), serializers, views, tests, seed_data command
frontend/src/
  App.jsx            shell, routing, login/register
  pages.jsx          map, report form, my reports, admin dashboard
  api.js             fetch wrapper with token + error formatting
  styles.css         red/black theme
```

## Tuning and known limits

- Duplicate radius and hotspot grid size are constants at the top of `backend/issues/views.py`.
- Photos are stored on local disk (`backend/media/`); use object storage in production.
- Set `DJANGO_DEBUG=0`, a real `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` and `CORS_ORIGINS` before deploying, and serve the built frontend (`npm run build`) plus `/api` and `/media` behind one web server.
- Not included: email notifications, request throttling, password reset, pagination of the public issue list.
