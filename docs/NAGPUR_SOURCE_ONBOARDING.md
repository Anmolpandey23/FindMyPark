# Nagpur parking source onboarding

Research and implementation completed overnight 18–19 December 2026 (Asia/Kolkata). The existing app remains running at http://127.0.0.1:3000/.

## Result and limits

Five real operator-documented parking facilities were added to a city-wide directory visible in the live driver interface. Two visitor facilities appear by default; the three hotel facilities appear only when “Include hotel guest parking” is selected. Every record includes a proper name, property address, source evidence, review date, review deadline, access qualifications, location limitations and pricing where published.

**These are operator-documented facilities, not five independently legally verified, open-now or vacant parking recommendations.** Exact parking entrances, legal permission evidence and parking hours remain insufficiently established. They were therefore not inserted as approved inventory and do not bypass the existing recommendation gates. The verified nearby recommendation result can still be empty. No current occupancy feed was discovered.

## Added records

| Facility | Location | Published price and conditions | Live source check |
| --- | --- | --- | --- |
| Nagpur Airport — Zone 03 General Parking | Airport, Sonegaon, Nagpur; operator-provided airport map link | General parking: car ₹70 / two-wheeler ₹50 for less than 3 hours; subsequent duration slabs are additional amounts, not hourly rates. No free parking period. Pick-up/drop-off fees are separate. | Successful |
| VR Nagpur — basement parking | Medical Square, Rambagh Layout, Untkhana, Nagpur 440003 | No operator tariff found; price unknown. B1 accessible parking and parking personnel documented. | Successful |
| Le Méridien Nagpur — guest parking | Wardha Road, Opp. MIHAN Flyover, Nagpur 441108 | Marriott publishes complimentary self-parking for hotel guests. This is not free public parking. Automated fetch could not confirm current text, so a current quote is suppressed. | Needs review / unavailable |
| Ginger Nagpur, Airport Road — guest car parking | Near Jaiprakash Metro Station, Orange City Mall, Plot No. 1B, Nagpur 440025 | Operator documents car parking; no operator tariff found. Guest access requires confirmation. | Needs review / unavailable |
| Ginger Nagpur, City Centre — guest car parking | Plot No. 3&4, Canal Road, City Centre, Nagpur 440010 | Operator documents car parking; no operator tariff found. Guest access requires confirmation. | Needs review / unavailable |

Primary references:

- [Nagpur Airport parking and tariff table](https://www.nagpurairport.in/transport-and-parking/parking). The dedicated parking page was fetched successfully. Its FAQ has inconsistent tariff text, which is called out in the UI. Construction-related access changes are also shown. Only Zone 03 general parking was listed; free departure drop-off was not mislabeled as free long-stay parking.
- [VR Nagpur operator services](https://vrnagpur.com/) and [operator location page](https://vrnagpur.com/Home/Location). The official embedded map references 21.1330092, 79.0967265. This is a centre map reference, not a surveyed parking entrance. Centre hours of 11:00–22:00 were not assumed to be parking hours. Vehicle compatibility stays unpublished rather than guessed.
- [Marriott / Le Méridien Nagpur](https://www.marriott.com/en-us/hotels/nagmd-le-meridien-nagpur/overview/). Public page reviewed through web research; server-side refresh could not confirm the page, so the UI marks the gap rather than claiming a fresh price.
- [Ginger Nagpur Airport Road](https://www.gingerhotels.com/hotels/ginger-nagpur) and [Ginger Nagpur City Centre](https://www.gingerhotels.com/hotels/ginger-nagpur-city-centre). Parking amenities and property addresses reviewed; neither reception hours nor hotel availability was converted into parking availability.

Historic Metro tenders and transport plans were not used as current operating permissions. Railway parking news described a real facility but current tariffs/access evidence was inconsistent, so no authoritative railway recommendation was fabricated. A [6 December railway tariff dispute report](https://www.thehitavada.com/Encyc/2026/12/6/rti-exposes-discrepancy-in-parking-rates-at-rly-stn.html) illustrates why access-control/drop-off fees must not be silently used as long-term parking prices. Public Photon searches also returned ambiguous or unrelated matches for several venue names; these were not assigned as verified entrances.

## What updates automatically

The API checks only the curated operator URLs on startup and approximately hourly while it remains running. The driver directory refreshes from the API every minute. This is periodic source monitoring, not an always-on occupancy connection or contracted availability guarantee.

The airport adapter isolates the reviewed General Parking table, validates all four duration rows and car/two-wheeler amounts, and can update those structured published prices when the provider changes them. Additional-charge wording is required for later rows. Unexpected layouts, missing evidence, errors, redirects and oversized responses fail conservatively. Current prices are suppressed after failed checks, stale checks or an overdue editorial review; historical notes remain explicitly historical.

Review deadlines are seven-day editorial deadlines, not invented legal authorization expiry dates. Source checks never renew editorial reviews, approve parking permission, infer operating hours or change occupancy. A bounded history records source status and tariff changes. Source fingerprints and timestamps are persisted in the existing cache table. No extra service or data subscription was introduced.

For continuous public operation, the API must be deployed and monitored. Real-time empty/full updates still require a reliable operator/observation feed. No website scraper can honestly promise that a bay is empty now.

## Implementation and validation

Added `backend/app/facilities.py`, `backend/app/data/nagpur_facilities.json`, `backend/tests/test_facilities.py`, and `frontend/components/DocumentedFacilities.tsx`. Updated the API lifespan/router, isolated test fixture, driver page and styles. Added this report, source register and refreshed API schema/source archive.

- Backend suite: **79 passed, 1 skipped**, 7 upstream deprecation warnings. The skipped test requires an external PostGIS test database.
- Backend Ruff lint: passed.
- Frontend ESLint and TypeScript: passed.
- Frontend existing suite: **12 passed**.
- Optimized production build: passed.
- Browser: verified default two-facility count, guest toggle increasing the count to five, airport tariff rows, source/freshness details and unknown vacancy labels. The isolated QA tab from the earlier sprint was closed.
- Live HTTP: `/api/v1/facilities` returned five records; airport and VR source checks succeeded; hotel checks correctly remained flagged.

New tests cover refusal to promote directory records into authorized/vacant inventory, price changes and refresh cooldown, missing evidence anchors, malformed/duplicate/drop-off tables, provider failure, review expiry, stale checks, administrator authorization, fixed-source registry, redirect rejection and response-size limits.

## Evidence files

- `FindMyPark-Nagpur-source-register.csv`: five names, addresses, access restrictions, original source URLs, review timestamps and historical published pricing notes.
- `FindMyPark-live-facilities.json`: actual live API response and source-check statuses.
- `nagpur-parking-evidence/manifest.json`: local research snapshot hashes and source URLs; no redistribution license is assumed.
- `FindMyPark-documented-airport.jpg`: completed live UI with actual operator tariff rows, not synthetic QA prices.

![Live operator-documented airport parking](FindMyPark-documented-airport.jpg)
