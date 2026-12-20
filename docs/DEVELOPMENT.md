[← FindMyPark](../README.md)

# Development and deployment

## Quick start

Clone the repository and choose one setup. Start each terminal in the repository root.

```sh
git clone https://github.com/Anmolpandey23/FindMyPark.git
cd FindMyPark
```

### Local development with SQLite

Use Python 3.11 and a recent Node.js 22 release with npm, matching [CI](../.github/workflows/ci.yml). The commands below use a macOS or Linux shell.

**Terminal 1 — API**

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.lock
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — web**

```sh
cd frontend
npm ci
npm run dev
```

Open [FindMyPark](http://127.0.0.1:3000/). Check [API health](http://127.0.0.1:8000/api/v1/health), browse the [interactive API reference](http://127.0.0.1:8000/docs) or download the running server’s [OpenAPI schema](http://127.0.0.1:8000/openapi.json).

Search for **Sitabuldi, Nagpur** to check destination lookup. External providers require internet access. An empty verified-only result is possible on a new database.

### Docker Compose with PostgreSQL and PostGIS

Copy [.env.example](../.env.example) to `.env` if the file does not already exist. Set a strong, unique `POSTGRES_PASSWORD` before starting.

```sh
docker compose up --build
```

[Compose](../compose.yaml) starts the database, runs Alembic migrations and launches the API and web services. Open [localhost:3000](http://localhost:3000/) to match the default Compose origin. Stop services with `docker compose down` to retain the database volume.

## Administration

For local development, register an account at [/operator](http://127.0.0.1:3000/operator). From the repository root, run the command below against your local database, replacing the example address with the registered email. Only a trusted database maintainer should assign administrator privileges.

```sh
cd backend
../.venv/bin/python -m app.bootstrap admin@example.com
```

For Compose, run `docker compose exec api python -m app.bootstrap admin@example.com` instead. Sign in separately at [/admin](http://127.0.0.1:3000/admin) with the promoted account. The administrator session is separate from driver and operator sessions.

- Create or edit a location, or import CSV or GeoJSON and review validation errors and duplicates.
- Record permission evidence, verification and expiry dates, permitted vehicles, access, opening hours and the source of capacity.
- Enter dated pricing evidence. Keep missing tariffs unknown and review changes in the audit history.
- Record a measured count only when its scope matches the reviewed capacity. Keep booking allocations separate from physical occupancy.

## Configuration

Use [.env.example](../.env.example) as the configuration reference. Export settings in the API shell for native development. For containers, check the variables passed to the API in [compose.yaml](../compose.yaml). Keep credentials out of the web bundle and version control.

| Settings | Purpose |
| --- | --- |
| `DATABASE_URL`, `APP_ORIGIN`, `COOKIE_SECURE` | Database connection, allowed web origin and HTTPS cookie configuration |
| `GEOCODER_URL`, `OSM_MAP_URL`, `PROVIDER_USER_AGENT` | Search, geographic data and provider identification |
| `OSRM_DRIVING_URL`, `OSRM_WALKING_URL` | Separate road and pedestrian routing profiles |
| `OCCUPANCY_FEED_*` | Authorized operator submissions for explicitly approved zones |
| `TOMTOM_PARKING_KEY`, `TOMTOM_PARKING_LICENSE`, `TOMTOM_MEASURED_SITES` | Optional licensed polling with reviewed site mappings |
| `STAC_URL`, `SEGMENTATION_MANIFEST` | Imagery catalogue and optional operator-supplied model |

Before enabling a feed, confirm data rights, facility identity, vehicle scope and capacity. Run one polling worker. Check integration health at `GET /api/v1/integrations/tomtom/status`. A successful provider connection alone does not establish coverage for every site.

## Deployment

| Service | Configuration | Responsibility |
| --- | --- | --- |
| Netlify | [netlify.toml](../netlify.toml) | Build the static Next.js export, publish `frontend/out` and proxy API requests |
| Render | [render.yaml](../render.yaml) · [startup script](../backend/start-render.sh) | Run migrations and serve the Dockerized FastAPI application |
| PostgreSQL / PostGIS | [Schema migrations](../backend/migrations/versions/) | Store spatial inventory, verification history, measurements and bookings |

For a separate deployment, update the Netlify proxy destination and Render `APP_ORIGIN` together. Set `COOKIE_SECURE=true` on HTTPS. Store credentials in the hosting environment.

The free Render service can sleep between visits. The Blueprint provisions a time-limited free database. Arrange durable storage, backups and a tested restore procedure before accepting production reservations.

Check [API health](https://findmypark-nagpur.netlify.app/api/v1/health) and [occupancy feed status](https://findmypark-nagpur.netlify.app/api/v1/integrations/occupancy/status) separately. A healthy API can still have no current parking observations.

## Testing

Run each block from the repository root after installing dependencies.

```sh
source .venv/bin/activate
ruff check backend
cd backend
python -m pytest -q
```

```sh
cd frontend
npm run lint
npm test
npm run build
npm run typecheck
```

[CI](../.github/workflows/ci.yml) also runs PostgreSQL migrations, a PostGIS radius query and a frontend dependency audit. The PostGIS test skips locally unless `POSTGIS_TEST_URL` points to a separate migrated test database. Before a public rollout, validate device permissions, route guidance, parking transitions and provider coverage against field observations.
