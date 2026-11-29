# UrbanPulse verification status

Last updated in a sandbox that had **no internet, no Docker, no PostgreSQL/PostGIS and no GDAL**.
Django, DRF, psycopg2, Vite, Leaflet and react-router could not be installed. Read this file
before trusting the project: several required checks have still NOT been run.

## Executed and passed

| Check | Result |
|---|---|
| `python -m compileall backend` (every backend file, including tests and migration) | PASS |
| `node --check` on `vite.config.js`, `api.js`, `auth.js` | PASS |
| esbuild compile of the whole React app (`main.jsx` and every import): JSX syntax and local import/export resolution | PASS |
| `package.json` parses | PASS |
| Browser smoke suite: real Chromium running the real React app code (`App.jsx`, `pages.jsx`, `api.js`) against a hand-written **mock** API: 20 tests (anonymous map and filters, login, registration errors, stale-token handling, route guards, report form, duplicate 409 panel with "different" and "support" paths, "I see this too", admin dashboard, admin status change, error states) | 20/20 PASS |
| The same 20 tests run against the original, unfixed frontend | 16 pass, 4 FAIL (these 4 match the defects fixed below, so the tests are able to fail) |

The smoke suite replaced `react-router-dom` and `react-leaflet` with minimal stand-ins and used a mock
server, so it checks the application's own React logic only. It does NOT verify the real backend, the real
Leaflet map, the real router, Vite's bundler, or the API contract against actual Django. The harness is
not shipped in this ZIP.

## NOT executed (cannot be claimed as passing)

- `pip install -r backend/requirements.txt`
- `python manage.py check`, `migrate`, `seed_data` against PostGIS, and database connectivity
- `python manage.py test` (the backend test suite). I traced each test against the view code by reading
  it and found no mismatch, but that is reasoning, not execution.
- `makemigrations --check` (migration/model drift)
- `npm install` and `npm run build` with the real dependencies
- Real end-to-end run (browser to Vite proxy to Django to PostGIS), including PostGIS `ST_DWithin`
  duplicate detection, photo upload, the Django admin and the analytics queries

## Defects found and fixed

1. **Migration index name drift.** The hand-written index name in `0001_initial.py` did not match what
   Django would auto-generate, which would likely make `makemigrations` emit a spurious rename migration.
   The index now has an explicit name (`issue_category_status_idx`) in both the model and the migration.
2. **Stale token broke public/auth endpoints.** DRF `TokenAuthentication` returns 401 for an invalid
   `Authorization` header even on open endpoints, and the frontend attached the stored token to every
   request. Fixes: login/register views no longer authenticate (backend), the frontend does not send the
   token to login/register, and on a 401 with a stored token it signs the user out and retries public GETs
   anonymously. A backend regression test was added (`test_auth_endpoints_ignore_stale_token_header`);
   it has not been run.
3. **Admin dashboard could hang on "Loading dashboard" forever** if the analytics request failed. It now shows the error.
4. **Admin "Save" swallowed errors** (for example a 403). Errors now appear in the row.
5. **No error handling on the map list, hotspots, "I see this too" or "My reports" loads.** Errors are now shown.
6. **Photo preview leaked an object URL on every render.** It is now memoised and revoked.
7. **Network failures** produced a raw browser error; they now show "Cannot reach the server."

## Remaining limitations

- Everything under "NOT executed" above. Run `docker compose up --build`, then
  `docker compose run --rm backend sh -c "python manage.py migrate --noinput && python manage.py test"`
  and `docker compose run --rm frontend npm run build` to complete verification.
- No `package-lock.json`: dependency versions float within the declared ranges, and Python requirements use
  open lower bounds. Pin them once a working build exists.
- Hotspots and the 30-day trend are computed in Python/SQL per request and the public issue list is not
  paginated; fine for demo data, not for large datasets.
- Photos are stored on local disk. No email notifications, throttling or password reset.
- The Compose credentials and Django secret are development-only.
