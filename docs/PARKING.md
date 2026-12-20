[← FindMyPark](../README.md)

# Parking and reservations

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

See [learning rules and privacy limits](DRIVER_UPDATES.md#adaptive-insights) for thresholds and known limitations.

## Imagery and bay detection

Sentinel-2 previews support area review. For licensed, georeferenced RGB imagery at 2–15 cm per pixel, the painted-divider detector can propose rectangles between repeated markings aligned with the image axes. Worn, angled or obstructed lines may be missed. Other stripes may produce false positives.

Candidates require review against a survey. They never set access rights, tariffs, capacity or current occupancy. The optional segmentation pipeline requires a separately supplied model. See [imagery processing and limitations](IMAGERY_AND_VOICE.md).

## Side-lane pilot in Nagpur

1. Pick a fixed main-street segment in Sitabuldi, Dharampeth or Sadar. Before publishing nearby lanes, count parked cars on that segment and collect voluntary search times in seconds. Record the weekday, time in IST and a field-sheet reference. Avoid names, plates and travel histories.
2. Confirm permission with the relevant authority and register the public site in Inventory. In Admin → Side lanes, inspect the pin and record the connecting street, evidence and all five field checks. Recheck after inventory edits and before the earlier of permission expiry or 30 days.
3. On the driver map, choose the vehicle and destination, then select a district under Side-lane parking. Check the walking route and availability separately. Drivers can use Time my parking search while stationary and share the result voluntarily. The timer does not upload observations.
4. Repeat counts on the same segment at the same weekday and local time, using the same observation duration. Enter both counts, timing samples and the field reference in Side lanes. Compare median search times and the change in parked cars. Repeat across several weeks and check neighbouring streets for displaced parking. A single comparison cannot establish cause.
5. Review access reports with residents and shops. Withdraw the lane label to remove it from pilot results. Suspend unsafe parking in Inventory as well.
