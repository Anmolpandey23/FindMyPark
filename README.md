<p align="center">
  <img src="frontend/public/brand/logo-transparent.png" width="104" alt="FindMyPark logo">
</p>

<h1 align="center">FindMyPark</h1>
<p align="center">Find parking a short walk from Nagpur’s busiest streets.</p>

<p align="center">
  <a href="https://findmypark-nagpur.netlify.app/"><strong>Open FindMyPark</strong></a> ·
  <a href="docs/DEVELOPMENT.md">Run locally</a> ·
  <a href="docs/PARKING.md">Parking guide</a>
</p>

## Why FindMyPark exists

Around Sitabuldi, Dharampeth and Sadar, drivers often stop along busy main roads because they cannot tell whether a nearby side lane has legal parking. Even an empty stretch of road might block a shop entrance, a footpath or emergency access.

**FindMyPark helps drivers decide where to park and how to finish the trip on foot.** It brings permission records, prices, recent space counts and walking directions into one map. Local operators manage the spaces they offer, and administrators review the evidence behind each site.

> **Pilot scope** · The side-lane filter covers three Nagpur districts. Results depend on current field reviews. A district can have no qualifying lanes, and citywide vacancy data is incomplete.

## A trip to Sitabuldi

1. **Search before leaving.** Open the [driver map](https://findmypark-nagpur.netlify.app/map), enter your destination and choose a car or two-wheeler. You can browse without an account or GPS access.
2. **Find a quieter approach.** Choose **Side-lane parking → Sitabuldi** for reviewed public sites. Compare walking distance, hours and rates. Open a listing to see where the information came from.
3. **Check whether you can reserve.** If the operator has released an hour, review the charge and confirm. Keep the booking reference. A reservation covers one space in the parking area for one hour, with payment on arrival.
4. **Drive, then walk.** Preview the road route to the parking area and the walking route to your destination. Spoken guidance is available. Travel times exclude live traffic.

Guest bookings are tied to the browser used to reserve. Open **My Bookings** in that browser to review a reservation or cancel before its start time.

## How a side lane reaches the map

**Operators** use the [operator dashboard](https://findmypark-nagpur.netlify.app/operator) to submit an entrance location, supporting evidence, vehicle types, capacity, hours and prices. Once approved, they can release hourly booking slots, report occupancy and check in drivers by reference.

**Administrators** use the [admin dashboard](https://findmypark-nagpur.netlify.app/admin) to review applications, manage bookings across sites and publish independently verified parking directly. An OpenStreetMap pin alone cannot establish permission.

For the side-lane pilot, an administrator records the connecting street and field evidence, then checks signage, road clearance, entrances, emergency access and pedestrian access. The review expires after **30 days** or when permission expires, whichever comes first. Administrators can investigate obstruction reports, withdraw a lane from the pilot or suspend the entire site.

When a driver searches, the API checks the review, public access, vehicle compatibility, opening hours and search radius. It excludes sites with a fresh count of zero remaining spaces. If no site qualifies, the driver sees an empty result and can widen the search.

## What the parking markers mean

Each **P** represents a parking area. The visible map requests updates every five seconds. Measured counts expire after two minutes, even if the map keeps refreshing.

| Marker | Meaning |
| --- | --- |
| Green | More than 20% of measured capacity remains, or an estimate indicates space |
| Amber | Some measured spaces remain, up to 20% of capacity |
| Red | The count or estimate indicates the area is full |
| Grey | Current availability is unknown |
| ≈ | The figure is an estimate that incorporates driver activity |

With consent, the app can use movement, time spent near a site and departure signals to refine a recent count. The web detector needs the page visible. GPS alone cannot identify an exact empty bay or establish permission.

**Availability and booking slots answer different questions.** A lot may have room for walk-ins after its online allocation sells out. Likewise, an unpublished price means the charge is unknown. Only an explicit zero rate means free parking.

## How the pilot measures impact

The pilot can start with field checks and voluntary timing, without installing sensors on every street. Drivers can use **Time my parking search** and share their result voluntarily. The timer stays on the page.

Administrators compare observations from the same street segment at the same weekday and time before and after a lane is listed. The dashboard reports the change in parked vehicles and median search time. Teams should repeat the counts and check neighbouring streets for displaced parking before drawing conclusions. [Field survey procedure](docs/PARKING.md#side-lane-pilot-in-nagpur)

## Architecture

| Layer | Technology and responsibility |
| --- | --- |
| Web | Next.js, React, TypeScript and Leaflet power the map and dashboards on Netlify. |
| API | Python and FastAPI on Render handle eligibility, site reviews, availability and reservations. |
| Storage | SQLAlchemy and Alembic manage parking records and schema changes. Local development uses SQLite and production uses PostgreSQL. |
| Maps and routes | OpenStreetMap provides map data, Photon supports place search and OSRM provides road and walking routes. |

## Run locally

Use Python 3.11, Node.js 22 and npm. From a macOS or Linux shell, clone the repository and start the API.

```sh
git clone https://github.com/Anmolpandey23/FindMyPark.git
cd FindMyPark
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.lock
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the web app from the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open `localhost:3000`. A fresh database may have no approved sites. Place search and routing require internet access.

[Development and testing](docs/DEVELOPMENT.md) · [Inventory verification](docs/NAGPUR_SOURCE_ONBOARDING.md) · [GPS and occupancy](docs/DRIVER_UPDATES.md) · [Location troubleshooting](docs/LOCATION_TROUBLESHOOTING.md)
