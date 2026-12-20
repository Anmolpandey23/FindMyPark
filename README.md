<p align="center">
  <img src="frontend/public/brand/logo-transparent.png" width="124" height="124" alt="FindMyPark logo">
</p>

<h1 align="center">FindMyPark</h1>
<p align="center">Find parking in Nagpur, reserve an hour and get directions for the final walk.</p>

<p align="center">
  <a href="https://findmypark-nagpur.netlify.app/"><strong>Try FindMyPark</strong></a> ·
  <a href="#quick-start">Run locally</a> ·
  <a href="#documentation">Documentation</a>
</p>

## How it works

Search for a destination such as **Sitabuldi, Nagpur**. Compare nearby parking for a car or two-wheeler by walking distance, access, price and availability. Open a listing to check its source and see whether you can reserve a space.

| Workspace | What you can do |
| --- | --- |
| [Driver map](https://findmypark-nagpur.netlify.app/map) | Browse without an account, save places, reserve an available hour and follow spoken directions. |
| [Operator dashboard](https://findmypark-nagpur.netlify.app/operator) | Submit a site for review, set hourly rates, release booking slots, report occupancy and check in drivers. |
| [Admin dashboard](https://findmypark-nagpur.netlify.app/admin) | Review applications, publish authorized sites directly, import inventory and manage bookings across locations. |

A confirmed booking reserves one space in the parking area for an hour. Drivers pay on arrival and can cancel before the start time in **My Bookings**. Keep the reference and use the same browser to manage a guest reservation.

## Reading availability

A lot can have empty spaces even when it has no online bookings left. Operators set booking limits separately from physical counts.

| Map marker | Meaning |
| --- | --- |
| Green | Spaces available |
| Amber | Up to 20% of measured capacity remains |
| Red | Full |
| Grey | Current availability unknown |

Measured counts expire after **two minutes**. The **≈** symbol identifies estimates that use a recent count and optional GPS reports. Drivers can search without sharing location.

Coverage varies by site. FindMyPark cannot confirm vacancies across all of Nagpur or identify an exact empty bay from GPS or satellite imagery alone. [Read how counts and estimates work](docs/PARKING.md#reading-the-map).

## Quick start

Use Python 3.11, Node.js 22 and npm. The local setup uses SQLite. Run these commands in a macOS or Linux shell.

**1. Clone the project and start the API**

```sh
git clone https://github.com/Anmolpandey23/FindMyPark.git
cd FindMyPark
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.lock
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**2. Start the web app** in another terminal from the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open the [local app](http://127.0.0.1:3000/) or [API reference](http://127.0.0.1:8000/docs). A new database may have no verified parking. Search and routing require internet access.

For Docker, administrator setup, testing and hosting, see the [development guide](docs/DEVELOPMENT.md).

## Technology

The [Next.js frontend](frontend/) uses React, TypeScript and Leaflet. It sends requests to the [Python FastAPI backend](backend/app/) through `/api/v1`. The API manages reservations and parking records with SQLAlchemy and Alembic, using SQLite locally or PostgreSQL with PostGIS.

OpenStreetMap supplies map data, Photon handles destination search and OSRM provides driving and walking routes. Netlify hosts the web app and proxies requests to Render. The free API service may take time to wake up on the first visit.

## Documentation

| Guide | Topics |
| --- | --- |
| [Parking and reservations](docs/PARKING.md) | Booking rules, map markers, bay reports and forecasts |
| [Development and deployment](docs/DEVELOPMENT.md) | Docker, configuration, administrator access, CI and tests |
| [Nagpur inventory](docs/NAGPUR_SOURCE_ONBOARDING.md) | Sources and verification evidence |
| [Occupancy and GPS](docs/DRIVER_UPDATES.md) | Data feeds, consent and estimate quality |
| [Location troubleshooting](docs/LOCATION_TROUBLESHOOTING.md) | Browser permissions and GPS errors |
| [Android field testing](docs/ANDROID.md) | Optional mobile client and trip detection |
| [Imagery and voice](docs/IMAGERY_AND_VOICE.md) | Satellite processing and spoken guidance |
