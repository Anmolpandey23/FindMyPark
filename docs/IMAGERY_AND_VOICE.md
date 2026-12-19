# Running imagery and voice

Start the backend from `backend/` with `../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`. Start the frontend from `frontend/` with `npm run build` then `npm start`. Use http://127.0.0.1:3000/. Backend dependencies install from `backend/requirements.lock`.

Provision an operator account through the registration API, then assign administrator rights locally from `backend/` using `../.venv/bin/python -m app.bootstrap YOUR_REGISTERED_EMAIL`. No default administrator password is provided. Open Operations → Open satellite imagery workspace, or `/imagery` after signing in. Click Retrieve & process real imagery. Results are broad-area previews with acquisition dates. Job APIs require admin access. Existing jobs: GET `/api/v1/imagery/jobs`; individual result: GET `/api/v1/imagery/jobs/{id}`. Visual candidates: GET `/api/v1/imagery/candidates`.

For licensed high-resolution imagery, run from `backend/`:

```sh
../.venv/bin/python -m app.process_raster --raster /absolute/path/image.tif --metadata /absolute/path/provenance.json --output /absolute/path/result.json --admin-email YOUR_REGISTERED_ADMIN_EMAIL
```

Metadata JSON must contain `provider`, timezone-aware `acquired_at`, `license`, `raw_reference` and a known `cloud_percentage`. Do not fill an unknown cloud percentage with zero. Input is trusted local RGB GeoTIFF, at most 128 MB and 1,048,576 pixels, projected in metres. No public raster or model file upload exists. Raster output is not an occupancy measurement.

`SEGMENTATION_MANIFEST` is an optional backend-only absolute path. A trusted manifest includes `version`, `architecture` (U-Net/DeepLabV3+/SegFormer/YOLO-seg), `weights` (relative ONNX file), `sha256`, `license`, `evaluation_reference`, positive `resolution_min_m`, `resolution_max_m`, `pixel_scale`, `threshold` between 0 and 1, optional RGB `mean`/`std`. Contract: one float32 NCHW RGB input normalized by pixel_scale, then (x-mean)/std; one first output N1HW probabilities [0,1] at input resolution. Use compatible dynamic image dimensions or a compatible AOI. Architecture-specific decoding must be part of the export. Do not point at arbitrary untrusted models. No model weights or evaluation claims are shipped. High-resolution imagery without a configured model returns `blocked_missing_model`.

Pricing/access is independent: admin PUT `/api/v1/admin/parking-zones/{zone_id}/terms` accepts `access`, `price_kind`, `amount`, `currency: INR`, `unit`, `operating_hours`, `restrictions`, `source`, `verified_at`, `valid_until`. Access values: public/customer_only/private/reserved/restricted/prohibited/unknown. Price values: free/paid/unknown. Paid requires a positive amount and hour/day/entry unit; free or unknown must omit amount/unit. This does not approve the zone: authorization remains a separate record. Opening hours and restrictions are source text, not a fully enforced schedule engine yet.

On the driver page open Voice assistant & turn guidance. Select English/Hindi/Marathi. Type a command or explicitly press Listen. Browser recognition may send audio to the browser vendor and may not support the selected language. Typed commands always remain available. Examples: `find car parking near me`, `find legal parking near Sitabuldi Nagpur`, `मेरे आसपास पार्किंग`, `माझ्या जवळ दुचाकी पार्किंग`, `खाली जगह`, `directions`, `थांबा`. Ambiguous place matches require choosing a destination. Directions require choosing a record first. Voice never invents a vacant bay.

After Show road route succeeds, the map route panel shows a prominent Start directions button. Press it to hear the route introduction immediately and begin foreground GPS turn announcements. Stop directions cancels speech and location watching. The panel shows the next maneuver and any location/audio error, even while the assistant is collapsed. The assistant also shows actual OSRM maneuvers. Read individual instructions, or start optional foreground GPS guidance. The page must stay open; readings stay on device and are not submitted as mobility data. Poor/stale GPS suspends guidance and off-route detection requests a new route. Stop voice & guidance releases the watcher. Use road signs and check access on arrival. Microphone and road navigation still need real-device acceptance tests.

## Painted divider review

The local GeoTIFF command also writes bay_candidates as WGS84 GeoJSON features. For near-vertical imagery at 2–15 cm per pixel with metric, axis-aligned transforms, painted-dividers-v1 searches for repeated bright straight lines 4–6.5 m long at 2.1–3.3 m spacing. Its strict alignment test can miss rotated, worn or occluded markings, and other stripes can produce false positives. Inspect candidates against a site survey. They never set counts, capacity, authorization or bookings. A missing segmentation model still blocks area segmentation. Sentinel previews cannot resolve these markings.

## Measured bays and GPS checks

For an approved area, use Report current bay occupancy under the operator area or admin Add parking → My parking areas. Submit a complete count immediately after inspection. Use only permanent public bay labels, including floor prefixes where necessary. Never enter vehicle plates or personal identifiers. The authorized occupancy feed can alternatively attach a bays object mapping each label to free or occupied. All labels must be distinct, match verified capacity and agree with the occupied count. Up to 1,000 labels are supported per report. Counts expire after two minutes. Bay status does not assign a reservation to a numbered space.

When later site or feed reports arrive, compare the preceding GPS estimate against carrying forward the previous count. The system uses up to 30 comparisons from the latest 100 observations for the current capacity record. After five comparisons it suppresses GPS estimates while their mean absolute error exceeds the unchanged-count baseline. The sample threshold is an engineering default. These comparisons do not constitute independent field validation.
