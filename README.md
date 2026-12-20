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

## Find a place to park

Search for a destination, choose a car or two-wheeler and compare parking by walking distance, access and price. Check the source on each listing, then get directions to the parking area and walk to your destination.

| Workspace | What you can do |
| --- | --- |
| [Driver map](https://findmypark-nagpur.netlify.app/map) | Search without an account, save places and reserve an hour where bookings are enabled. |
| [Operator dashboard](https://findmypark-nagpur.netlify.app/operator) | Submit a site for review, set rates, release slots, report occupancy and check in drivers. |
| [Admin dashboard](https://findmypark-nagpur.netlify.app/admin) | Review operators, publish authorized sites, inspect side-lane reports and manage bookings. |

## Side-lane pilot

Drivers looking for parking near **Sitabuldi, Dharampeth or Sadar** can use the **Side-lane parking** filter. A public site qualifies only after an administrator checks permission, signage, road clearance, entrances, pedestrian access and emergency access. Reviews expire after 30 days or sooner if permission lapses.

The pilot tracks two outcomes — how long drivers spend searching and how many cars park along the main street. Drivers can time a search privately. Administrators can compare field observations taken on the same weekday at the same time. [Read the pilot procedure](docs/PARKING.md#side-lane-pilot-in-nagpur).

## Availability and bookings

- **Map counts** expire after two minutes. Grey means availability is unknown. The ≈ symbol marks an estimate. Coverage varies by location.
- **Reservations** use slots released by the operator. A confirmed booking holds one space for an hour. Pay on arrival and manage guest reservations in **My Bookings** using the same browser.

## Development

The map uses **Next.js, React, TypeScript and Leaflet**. A **FastAPI** backend manages parking records and reservations through **SQLAlchemy**, with **SQLite** for local development and **PostgreSQL** in production.

[Setup, tests and deployment](docs/DEVELOPMENT.md) · [Inventory verification](docs/NAGPUR_SOURCE_ONBOARDING.md) · [GPS and occupancy](docs/DRIVER_UPDATES.md)
