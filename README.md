<p align="center">
  <img src="frontend/public/brand/logo-transparent.png" width="124" height="124" alt="FindMyPark logo">
</p>

<h1 align="center">FindMyPark</h1>
<p align="center"><strong>Parking discovery, navigation and reservations in Nagpur, India</strong></p>
<p align="center">
  <a href="https://github.com/Anmolpandey23/FindMyPark/actions/workflows/ci.yml"><img src="https://github.com/Anmolpandey23/FindMyPark/actions/workflows/ci.yml/badge.svg?branch=main" alt="Frontend and backend verification"></a>
</p>
<p align="center">
  <a href="https://findmypark-nagpur.netlify.app/">Home</a> ·
  <a href="https://findmypark-nagpur.netlify.app/map">Driver map</a> ·
  <a href="https://findmypark-nagpur.netlify.app/operator">Operator dashboard</a> ·
  <a href="https://findmypark-nagpur.netlify.app/admin">Administration</a>
</p>

FindMyPark helps drivers compare parking for cars and two-wheelers, check access and pricing, and plan the drive and final walk. Parking operators can publish hourly allocations and check drivers in. Administrators review authorization evidence and can manage locations directly.

> [!IMPORTANT]
> **Discovery MVP.** A map pin shows a location. A recent count describes physical occupancy. A published booking window offers reservable spaces. These signals are independent. Coverage depends on participating sites and authorized data sources. Citywide live occupancy and automatic detection of individual empty bays remain unverified.

[Driver guide](#driver-guide) · [Bookings](#bookings-and-site-management) · [Map legend](#reading-the-map) · [Technology](#technology) · [Quick start](#quick-start) · [Deployment](#deployment) · [Testing](#testing)

## Driver guide

Drivers can use the map without signing in. Location sharing is optional. The guest session uses a 90-day browser cookie. Clearing cookies, switching devices or letting the session expire can remove access to reservations. Keep your booking reference.

1. **Find a destination.** Search by place name or coordinates, or allow location access. Check the reported GPS accuracy and age before starting navigation.
2. **Compare parking.** Switch between the map and list. Filter by car or two-wheeler, price, access and availability. Use verified-only results to restrict discovery to reviewed options.
3. **Inspect the evidence.** Open a parking card to check the source, operating hours, capacity and tariff. A mapped location alone does not establish permission to park. An unknown price does not mean free parking.
4. **Plan the trip.** Preview the driving route and walking leg, then start spoken directions. Route times exclude live traffic.
5. **Save or reserve.** Saved places stay in the browser. Review reservations in **My Bookings** and cancel eligible bookings before their start time. When no hours are available, **Notify me** adds an in-app watch. Only a confirmed reservation generates a booking reference.

## Bookings and site management

| Role | Where to start | Workflow |
| --- | --- | --- |
| Driver | [Map](https://findmypark-nagpur.netlify.app/map) | Choose a vehicle and parking area, select an available hour, review the charge and confirm. |
| Operator | [Operator dashboard](https://findmypark-nagpur.netlify.app/operator) | Register, submit entrance coordinates, capacity, hours, rates and evidence. After review, release spaces and check in drivers by reference. |
| Administrator | [Admin dashboard](https://findmypark-nagpur.netlify.app/admin) | Review applications, manage inventory, search reservations and record check-ins. Use **Add parking** to publish an independently verified area without operator registration. |

### Booking rules

- Each reservation covers one hour at a parking area. It does not assign a numbered bay. Times are shown in India Standard Time (UTC+05:30).
- Publish future whole hours within 30 days. Administrators can release up to 24 consecutive hours at once. Each hour must fall within the approved operating schedule and authorization period.
- Set the hourly charge in INR. An explicit zero means free parking. Paid bookings use payment on arrival.
- Drivers can cancel before the start time. To pause new sales, reduce the allocation to the number already booked. Existing reservations must be honoured.

## Reading the map

Each **P** represents a parking area. The visible map requests updates every five seconds. A refresh does not extend the lifetime of a measurement.

| Marker | Meaning |
| --- | --- |
| Green P | More than 20% of measured capacity remains, or a labelled estimate shows space |
| Amber P | Measured availability is above zero and at most 20% |
| Red P | The count or labelled estimate shows zero spaces remaining |
| Grey P | No usable current count or estimate |
| ≈ | The displayed figures incorporate driver activity |

Measured counts expire after **120 seconds**. The app checks that occupied and remaining spaces add up to capacity. When staff or an authorized feed report every marked bay, the detail panel can also show individual labels and their last reported state.

**Reporting bays.** In the operator dashboard or under **Admin → Add parking → My parking areas**, choose **Report current bay occupancy**. Enter each physical label exactly once under free or occupied. Include floor prefixes where needed. The report must match verified capacity. Labels are public, so exclude licence plates and personal information.

For eligible open, approved public parking, the app can adjust a recent measured count using opt-in GPS events. It adds detected departures and subtracts detected arrivals from the starting number of free spaces. The estimate expires within **10 minutes of the starting count**. Missed trips and passengers can affect the result. Estimates do not establish booking inventory or permission to park.

**GPS quality checks.** Each subsequent eligible feed or staff count can be compared with the GPS estimate and the previous unadjusted count. The app uses up to 30 comparisons from the latest 100 observations for the current capacity record. After at least five comparisons, it pauses GPS estimates when their mean absolute error exceeds the unchanged-count baseline. These thresholds still require field validation.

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

The [web client](frontend/) sends same-origin requests to `/api/v1`. Next.js forwards requests in local development and Netlify proxies them in the hosted deployment. The [FastAPI service](backend/app/) manages inventory, reservations, database access and provider credentials. The [Android field-test client](android/) is optional.

### Imagery and bay detection

Sentinel-2 previews support area review. For licensed, georeferenced RGB imagery at 2–15 cm per pixel, the painted-divider detector can propose rectangles between repeated markings aligned with the image axes. Worn, angled or obstructed lines may be missed. Other stripes may produce false positives.

Candidates require review against a survey. They never set access rights, tariffs, capacity or current occupancy. The optional segmentation pipeline requires a separately supplied model. See [imagery processing and limitations](docs/IMAGERY_AND_VOICE.md).

## Quick start

Clone the repository and choose one setup. Start each terminal in the repository root.

```sh
git clone https://github.com/Anmolpandey23/FindMyPark.git
cd FindMyPark
```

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

## Deployment

| Service | Configuration | Responsibility |
| --- | --- | --- |
| Netlify | [netlify.toml](netlify.toml) | Build the static Next.js export, publish `frontend/out` and proxy API requests |
| Render | [render.yaml](render.yaml) · [startup script](backend/start-render.sh) | Run migrations and serve the Dockerized FastAPI application |
| PostgreSQL / PostGIS | [Schema migrations](backend/migrations/versions/) | Store spatial inventory, verification history, measurements and bookings |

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

[CI](.github/workflows/ci.yml) also runs PostgreSQL migrations, a PostGIS radius query and a frontend dependency audit. The PostGIS test skips locally unless `POSTGIS_TEST_URL` points to a separate migrated test database. Before a public rollout, validate device permissions, route guidance, parking transitions and provider coverage against field observations.

## Guides

- [Nagpur sources and evidence](docs/NAGPUR_SOURCE_ONBOARDING.md)
- [Occupancy providers and opt-in driver signals](docs/DRIVER_UPDATES.md)
- [GPS troubleshooting](docs/LOCATION_TROUBLESHOOTING.md)
- [Android field testing](docs/ANDROID.md)
- [Imagery and voice guidance](docs/IMAGERY_AND_VOICE.md)
