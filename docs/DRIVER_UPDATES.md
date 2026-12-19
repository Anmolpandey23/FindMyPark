# Nagpur availability inputs

The map establishes a private guest session through `POST /api/v1/driver-session`. The browser cookie lasts up to 90 days. Anyone using the same browser profile shares this session. Consent starts off for each new guest. Distinct sessions do not prove distinct drivers. Multiple browsers and cleared cookies can inflate participation, so these signals must remain advisory.

TomTom [Parking Availability](https://docs.tomtom.com/parking-api/documentation/parking-availability/parking-availability-api/parking-availability) requires explicit access. India market support does not confirm individual sites. No Nagpur feed is provisioned. Park+ booking listings are not count data.

Run a single polling worker (one backend process). Set backend environment variables only after confirming rights to display and retain counts, measured whole-zone scope, site identity, vehicle scope and verified matching capacity. Keep query strings out of proxy and HTTP debug logs.

- TOMTOM_PARKING_KEY holds the licensed API key.
- TOMTOM_PARKING_LICENSE holds the data-use reference, never a secret.
- TOMTOM_MEASURED_SITES holds a JSON array of objects with zone_id (reviewed local UUID), parkingAvailability (TomTom UUID) and capacity (verified positive integer). Do not bind OSM IDs, predictions, partial lots or reservable-only subsets.
- Restart the backend. Check GET /api/v1/integrations/tomtom/status. Each cycle polls sites sequentially and waits 60 seconds. Counts expire 120 seconds after acquisition. The separate operator push endpoint remains independent.

On the map, enable movement consent in Privacy. Select an area and expand Automatic parking detection. Start before driving. Keep the page visible and the area open. The detector uses accurate foreground fixes, two driving intervals, three minutes of dwell and a later outward drive. It cannot distinguish passengers or guarantee parking. Browser suspension, poor accuracy and gaps can cause missed events. Do not interact with the phone while driving.

Only the latest area and possible transition per browser session are stored for this feature. Trends require three matching browser sessions within ten minutes. Consent revocation or movement deletion clears the account signal. The separate raw movement sharing control has its own retention policy. Field validation is pending.

## Adaptive insights

`GET /api/v1/parking-zones/{zone_id}/patterns` recomputes summaries from the existing database. The open card refreshes every minute. No additional training service or persistent driver profile is required.

### Forecasts

Only eligible public zones with current capacity evidence are considered. The next six hourly starts are checked against access, authorization and opening hours. Each completed hour contributes its median measured vacancy. A capacity change resets the usable history. Unreliable counts below 0.9 and out-of-range observations are excluded.

Each forecast needs at least four observations on distinct matching weekdays within 84 days, with a match no more than 21 days before the target. From seven matching dates onward, a bounded least-squares trend across the ordered samples can replace the median if it reduces historical absolute error. Each historical prediction is evaluated using preceding samples only. Four dates give just one test prediction. Reported error is in spaces and is not a guarantee of future accuracy. A busiest hour requires at least three qualifying hours on the same weekday.

Reports never train the measured-count model. A recent outcome needs three distinct browser sessions within 30 minutes. The same weekday and local hour summary uses one latest relevant outcome per browser session, excluding today, within 30 days. It needs at least eight browser sessions across four dates. If three quarters report the lot full or three quarters found parking, the summary shows that tendency. Otherwise it shows mixed results.

### Discovery and retention

The optional one-trip detector requires a separate start after movement consent. GPS fixes stay on the device for this detector. A possible stop after driving and three minutes of dwell sends a cell rounded to 0.001 degrees through `POST /api/v1/mobility/discovery`. Detection stops after submission, an hour, a hidden page or cancellation. A passenger, traffic jam or private stop can trigger it. Rounding reduces precision but does not guarantee anonymity.

Only the latest cell per browser session is retained. Cells expire from review after 24 hours and are swept every five minutes while the API runs. Revocation or mobility deletion removes them. Five distinct consenting browser sessions in one cell or five browser sessions reporting parking at the same mapped place in 30 days create a review lead. The admin endpoint excludes areas within 90 m of an existing live inventory point. Nearby separate facilities can therefore be missed. A lead disappears when evidence expires.

For mapped leads, a parking report contributes to estimated participation for at most 30 minutes until another outcome from that browser session. The third-highest daily peak is shown only if at least five overlapping reports recur on three dates. This is a survey aid, not vehicle capacity. Multiple passengers can report the same vehicle and many drivers may never use the app.

Run one polling API process. Secondary processes can set `DISABLE_PROVIDER_POLLING=1` to leave external refresh to the primary process while keeping data retention active.

## Optional bay learning

This browser-only option requires a separate selection each detection session. The one-trip discovery tool and Android client do not send precise bay cells. Use the feature only in outdoor public parking. A one-metre grid cell reveals a precise stopping location.

- The existing drive and three-minute stop detector must fire. The precision window requires at least eight fixes over at least two minutes, each reporting accuracy of one metre or better. A gap above 30 seconds resets the window. All positions must be within one metre of the rounded centre. Typical phone fixes may never qualify.
- The browser sends the rounded centre at 0.00001 degree resolution to `POST /api/v1/mobility/bays`. Departure reuses that browser session's latest accepted cell. No track is sent by this detector. The API checks consent and the current cached parking polygon. The browser's GPS quality cannot be independently verified. Mapped boundaries may contain non-parking space, and multiple floors cannot be distinguished.
- Only the latest contribution per browser session counts. It expires after 24 hours and is removed on consent revocation or movement deletion. The regular five-minute retention sweep deletes expired rows. Five distinct browser sessions in one cell within that window create a shared candidate, kept for 30 days after the most recent qualifying consensus. The shared position contains no account IDs and survives individual deletion. Nearby competing cells are suppressed.
- The selected lot polls `GET /api/v1/parking-zones/{zone_id}/bays` every ten seconds. Zoom to level 20 or closer. Red means a possible arrival and green a possible departure. Both revert to grey after two minutes or when reports conflict. A single recent report may affect a learned cell. No signal changes a reservation, legal permission, measured availability or capacity.
