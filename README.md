<p align="center">
  <img src="frontend/public/brand/logo-transparent.png" width="164" height="164" alt="FindMyPark">
</p>

# FindMyPark

**Parking discovery and navigation for Nagpur, India**

FindMyPark helps drivers compare parking near a destination, check access and pricing, and plan the drive to a parking area and the walk to their destination. Administrators can review permission evidence, maintain inventory and record occupancy.

[Quick start](#quick-start) · [Availability](#reading-the-map) · [Technology](#technology) · [Configuration](#configuration) · [Testing](#testing) · [Guides](#guides)

> **Project status — discovery MVP.** The map can show real places without a live count. Citywide occupancy coverage is unconfirmed. The repository includes no licensed Nagpur occupancy feed, and only participating locations can offer reservations.

## Try the map

Use the destination field or **Use current location** on the landing page, or [open the map directly](http://127.0.0.1:3000/map). Drivers have a private browser session with a 90-day cookie. Clearing cookies, changing devices or session expiry removes access to guest reservations. Keep reservation references. Location sharing remains optional. Administrative APIs still require operator credentials.

## Driver experience

1. **Find a destination.** Search by place name or coordinates, or allow location access. Check the reported GPS accuracy and age before starting navigation.
2. **Compare parking.** Switch between the map and list. Filter by car or two-wheeler, price, access and availability. Use verified-only results to restrict discovery to reviewed options.
3. **Inspect the evidence.** Open a parking card to check the source, operating hours, capacity and tariff. A mapped location alone does not establish permission to park. An unknown price does not mean free parking.
4. **Plan the trip.** Preview the driving route and walking leg, then start spoken directions. Route times exclude live traffic.
5. **Save or reserve.** Saved places stay in the browser. Review reservations in **My Bookings** and cancel eligible bookings before their start time. A request for booking support or a link to another provider does not confirm a reservation.

## Reading the map

A **P** represents a parking area. Counts describe the whole area and cannot identify a specific empty bay.

| Marker | Meaning |
| --- | --- |
| Green P | More than 20% of measured capacity remains, or a labelled estimate shows space |
| Amber P | Measured availability is above zero and at most 20% |
| Red P | The count or labelled estimate shows zero spaces remaining |
| Grey P | No usable current count or estimate |
| ≈ | The displayed figures incorporate driver activity |

Measured counts expire after **120 seconds**. The app checks that occupied and remaining spaces add up to capacity. Refreshing the map cannot make an old observation current.

For eligible open, approved public parking, the app can adjust a recent measured count using opt-in GPS events. It adds detected departures and subtracts detected arrivals from the starting number of free spaces. The estimate expires within **10 minutes of the starting count**. Missed trips and passengers can affect the result. Estimates do not establish booking inventory or permission to park.

The browser detector needs a visible page. The optional Android field-test client uses a foreground service with a persistent notification. Drivers can revoke consent. Raw movement sharing is a separate control.

## Adaptive parking insights

Open a parking card to see **Parking outlook** when enough evidence exists. The app compares upcoming hours in India Standard Time, highlights the best estimated hour and shows past forecast errors. A missing outlook means the required history or access evidence is unavailable. Forecasts never change the live P marker, reservations or legal status.

- **Learn from counts.** Each request uses up to 12 weeks of reliable observations for the current capacity. A forecast needs four matching weekday and hour samples from different dates. The app tests a weekly trend against the historical median as new counts arrive.
- **Learn from reports.** The app summarizes recent reports separately and shows longer-term patterns only when at least eight accounts contributed on four or more dates. Feedback remains unverified.
- **Suggest a missing area.** Enable mobility consent in Privacy and choose **Help find missing parking areas** before a public parking trip. The browser detects a possible stop locally. It shares one rounded grid cell and stops. This feature runs only while the page is visible.
- **Learn possible bays.** At an eligible mapped parking polygon, enable movement consent, open **Browser parking detection**, select **Learn possible bays automatically for this session** and start detection. Keep the page and parking details visible. When five browser sessions agree on a precise cell, **Zoom to possible bays** becomes available. The overlay shows recent GPS hints separately from the measured area count. It does not establish legal access, a surveyed layout or a guaranteed space.
- **Review a suggestion.** Administrators open **Review suggested parking areas** and create an unverified draft. Independent checks of boundaries, access rights, vehicle types and capacity are still required.

See [learning rules and privacy limits](docs/DRIVER_UPDATES.md#adaptive-insights) for thresholds and known limitations.

## Technology

| Layer | Technology | Role |
| --- | --- | --- |
| Web | Next.js 15, React 19, TypeScript, Leaflet | Driver map, parking details and administration |
| Device | Browser Geolocation and Web Speech APIs, Android Java | Location fixes, spoken guidance and optional trip detection |
| API | Python, FastAPI, Uvicorn, HTTPX | Search, inventory, accounts, bookings and provider requests |
| Storage | SQLAlchemy 2, Alembic, SQLite, PostgreSQL 16 with PostGIS | Local development, migrations and spatial storage |
| Geography | OpenStreetMap, Photon, OSRM | Map data, destination lookup and driving or walking routes |
| Imagery | STAC, Sentinel-2, Rasterio, NumPy, ONNX Runtime | Area review and optional model integration |
| Delivery | Docker Compose, GitHub Actions, pytest, Ruff, ESLint, Node test runner | Local services and automated checks |

The [web client](frontend/) calls the [API](backend/) through the Next.js proxy. The API owns database access and provider credentials. The [Android client](android/) is optional. Archived satellite imagery provides area context only. It cannot confirm live vacancies, tariffs or legal permission. No trained model weights are bundled.

## Quick start

Run commands from the repository root. Choose one setup to avoid port conflicts.

### Local development with SQLite

Use Python 3.11 and a recent Node.js 22 release with npm, matching [CI](.github/workflows/ci.yml). The commands below use a macOS or Linux shell.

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

Copy [.env.example](.env.example) to `.env` if the file does not already exist. Set a strong, unique `POSTGRES_PASSWORD` before starting.

```sh
docker compose up --build
```

[Compose](compose.yaml) starts the database, runs Alembic migrations and launches the API and web services. Open [localhost:3000](http://localhost:3000/) to match the default Compose origin. Stop services with `docker compose down` to retain the database volume.

## Administration

Provision the operator via the protected deployment process or the existing registration API. For local SQLite development, run the following from the repository root with the registered email address.

```sh
cd backend
../.venv/bin/python -m app.bootstrap admin@example.com
```

For Compose, run `docker compose exec api python -m app.bootstrap admin@example.com` instead. Authenticate through the operator API and open [Administration](http://127.0.0.1:3000/admin) on the same origin as the app.

- Create or edit a location, or import CSV or GeoJSON and review validation errors and duplicates.
- Record permission evidence, verification and expiry dates, permitted vehicles, access, opening hours and the source of capacity.
- Enter dated pricing evidence. Keep missing tariffs unknown and review changes in the audit history.
- Record a measured count only when its scope matches the reviewed capacity. Keep booking allocations separate from physical occupancy.

## Configuration

Use [.env.example](.env.example) as the configuration reference. Export settings in the API shell for native development. For containers, check the variables passed to the API in [compose.yaml](compose.yaml). Keep credentials out of the web bundle and version control.

| Settings | Purpose |
| --- | --- |
| `DATABASE_URL`, `APP_ORIGIN`, `COOKIE_SECURE` | Database connection, allowed web origin and HTTPS cookie configuration |
| `GEOCODER_URL`, `OSM_MAP_URL`, `PROVIDER_USER_AGENT` | Search, geographic data and provider identification |
| `OSRM_DRIVING_URL`, `OSRM_WALKING_URL` | Separate road and pedestrian routing profiles |
| `OCCUPANCY_FEED_*` | Authorized operator submissions for explicitly approved zones |
| `TOMTOM_PARKING_KEY`, `TOMTOM_PARKING_LICENSE`, `TOMTOM_MEASURED_SITES` | Optional licensed polling with reviewed site mappings |
| `STAC_URL`, `SEGMENTATION_MANIFEST` | Imagery catalogue and optional operator-supplied model |

Before enabling a feed, confirm data rights, facility identity, vehicle scope and capacity. Run one polling worker. Check integration health at `GET /api/v1/integrations/tomtom/status`. A successful provider connection alone does not establish coverage for every site.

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

[CI](.github/workflows/ci.yml) also exercises PostgreSQL migrations. Before a public rollout, validate device permissions, route guidance, parking transitions and provider coverage against field observations.

## Guides

- [Nagpur sources and evidence](docs/NAGPUR_SOURCE_ONBOARDING.md)
- [Occupancy providers and opt-in driver signals](docs/DRIVER_UPDATES.md)
- [GPS troubleshooting](docs/LOCATION_TROUBLESHOOTING.md)
- [Android field testing](docs/ANDROID.md)
- [Imagery and voice guidance](docs/IMAGERY_AND_VOICE.md)
