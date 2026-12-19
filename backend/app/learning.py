"""Rolling evidence summaries. Never mutate inventory, bookings or observed counts."""
from collections import Counter, defaultdict
from datetime import timedelta
from statistics import mean, median
from zoneinfo import ZoneInfo

from sqlalchemy import select

from .db import (Arrival, Authorization, Capacity, CommunityOutcome, Consent,
                 CountEvidence, ExternalCache, Observation, ParkingTerms, Zone, ZoneProfile)
from .domain import parse_time, distance_m
from .inventory_policy import eligibility, current_terms

IST = ZoneInfo("Asia/Kolkata")


def predict(series):
    """Use a fitted weekly trend only after it improves walk-forward error."""
    def trend(values):
        n = len(values)
        center = (n-1)/2
        slope = sum((i-center)*v for i, v in enumerate(values)) / sum(
            (i-center)**2 for i in range(n))
        return max(min(values), min(max(values), mean(values) + (n-center)*slope))

    def choose(values):
        if len(values) >= 7:
            def loss(model):
                return sum(abs(model(values[:i])-values[i]) for i in range(3, len(values)))
            if loss(trend) < loss(median):
                return trend
        return median

    errors = [abs(round(choose(series[:i])(series[:i])) - series[i]) for i in range(3, len(series))]
    model = choose(series)
    return round(model(series)), round(mean(errors), 1), model.__name__


def patterns(rows, capacity, at, allowed):
    # Aggregate each local date separately so frequent polling cannot dominate.
    buckets = defaultdict(lambda: defaultdict(list))
    peak = None
    start = max(at - timedelta(days=84), parse_time(capacity.verified_at))
    current = at.astimezone(IST).replace(minute=0, second=0, microsecond=0)
    for obs, proof in rows:
        stamp = parse_time(obs.acquired_at)
        if not start <= stamp < current or obs.reliability < .9:
            continue
        if not 0 <= obs.occupied <= capacity.spaces or not proof:
            continue
        if (proof.data.get("capacity") != capacity.spaces or
                proof.data.get("capacity_verified_at") != capacity.verified_at):
            continue
        local = stamp.astimezone(IST)
        buckets[local.weekday(), local.hour][local.date()].append(capacity.spaces - obs.occupied)
        peak = max(peak or 0, obs.occupied)
    forecasts = []
    for offset in range(1, 7):
        target = current + timedelta(hours=offset)
        dates = buckets[target.weekday(), target.hour]
        if len(dates) < 4 or (target.date() - max(dates)).days > 21 or not allowed(target):
            continue
        series = [median(dates[d]) for d in sorted(dates)]
        # Rolling backtest. Only earlier weeks may predict each held-out week.
        free, error, model = predict(series)
        forecasts.append(dict(start=target.isoformat(), free=free, model=model,
                              weeks=len(series), error=error,
                              low=int(min(series)), high=int(max(series))))
    weekday = at.astimezone(IST).weekday()
    typical = [(median([median(samples) for samples in days.values()]), hour)
               for (day, hour), days in buckets.items() if day == weekday and len(days) >= 4
               and (current.date()-max(days)).days <= 21]
    busiest = min(typical)[1] if len(typical) >= 3 and min(typical)[0] < max(typical)[0] else None
    return dict(hours=forecasts, peak=peak, busiest=busiest)


def insights(db, place, at):
    zone = db.get(Zone, place)
    result = dict(hours=[], peak=None, reports=[])
    if zone and zone.mode != "live":
        return result
    model, key = (Arrival, Arrival.zone_id) if zone else (CommunityOutcome, CommunityOutcome.place_id)
    latest = {}
    for row in db.scalars(select(model).where(
            key == place, model.timestamp > (at-timedelta(minutes=30)).isoformat(),
            model.timestamp <= at.isoformat()).order_by(model.timestamp.desc())):
        latest.setdefault(row.user_id, row.outcome)
    result["reports"] = [state for state, n in Counter(latest.values()).items()
                         if n >= 3 and state in ("parked", "full", "inaccessible", "left")]
    # Compare voluntary outcomes separately. Reporting bias precludes a vacancy count.
    local = at.astimezone(IST)
    responses = {}
    for row in db.scalars(select(model).where(
            key == place, model.timestamp > (at-timedelta(days=30)).isoformat(),
            model.timestamp <= at.isoformat(), model.outcome.in_(["parked", "full"])
    ).order_by(model.timestamp.desc())):
        stamp = parse_time(row.timestamp).astimezone(IST)
        if stamp.date() != local.date() and stamp.weekday() == local.weekday() and stamp.hour == local.hour:
            responses.setdefault(row.user_id, (stamp.date(), row.outcome))
    if (len(responses) >= 8 and len({d for d, _ in responses.values()}) >= 4
            and (local.date()-max(d for d, _ in responses.values())).days <= 21):
        ratio = mean(state == "full" for _, state in responses.values())
        result["history"] = ("often full" if ratio >= .75 else
                             "usually found parking" if ratio <= .25 else "mixed results")
    if not zone or not zone.vehicles:
        return result
    cap = db.get(Capacity, place)
    profile = db.get(ZoneProfile, place)
    auth = db.scalar(select(Authorization).where(Authorization.zone_id == place))
    terms = db.get(ParkingTerms, place)

    def allowed(t):
        tariff = current_terms(terms.terms, t) if terms else None
        return (not tariff or tariff["access"] == "public") and eligibility(
            zone, auth, profile.data, zone.vehicles[0], t)[0]

    if not cap or not profile or not allowed(at):
        return result
    rows = db.execute(select(Observation, CountEvidence).join(
        CountEvidence, CountEvidence.observation_id == Observation.id).where(
        Observation.zone_id == place, Observation.acquired_at >= (at-timedelta(days=84)).isoformat()))
    result.update(patterns(rows, cap, at, allowed))
    return result


def repeated_load(events):
    """Recurring participation proxy for survey planning, never a real capacity."""
    # A parked report can contribute for 30 minutes at most, until a later
    # outcome cancels it. Each account contributes once at a time.
    active = {}
    peaks = Counter()
    for event in sorted(events, key=lambda e: e.timestamp):
        stamp = parse_time(event.timestamp)
        active = {uid: t for uid, t in active.items() if stamp-t < timedelta(minutes=30)}
        active.pop(event.user_id, None)
        if event.outcome == "parked":
            active[event.user_id] = stamp
            day = stamp.astimezone(IST).date()
            peaks[day] = max(peaks[day], len(active))
    values = sorted(peaks.values(), reverse=True)
    return values[2] if len(values) >= 3 and values[2] >= 5 else None


def review(db, at):
    """Coarse cells only. One vote per consenting account, no user data in output."""
    cells = Counter()
    rows = db.scalars(select(ExternalCache).join(
        Consent, ExternalCache.key == "discovery:" + Consent.user_id).where(
        Consent.granted.is_(True), ExternalCache.fetched_at > (at-timedelta(hours=24)).isoformat(),
        ExternalCache.fetched_at <= at.isoformat()))
    for row in rows:
        cells[row.payload["y"], row.payload["x"]] += 1
    known = list(db.scalars(select(Zone).where(Zone.mode == "live")))
    leads = []
    for (y, x), n in cells.most_common():
        lat, lon = y/1000, x/1000
        if n >= 5 and not any(distance_m(lat, lon, z.lat, z.lon) < 90 for z in known):
            leads.append(dict(lat=lat, lon=lon, reason="Repeated possible stops", name=""))
    # Repeated voluntary parking reports can also identify mapped places to survey.
    groups = defaultdict(set)
    sites = {}
    observations = defaultdict(list)
    for row in db.scalars(select(CommunityOutcome).where(
            CommunityOutcome.timestamp > (at-timedelta(days=30)).isoformat(),
            CommunityOutcome.timestamp <= at.isoformat()
    ).order_by(CommunityOutcome.timestamp.desc())):
        observations[row.place_id].append(row)
        if row.outcome != "parked":
            continue
        groups[row.place_id].add(row.user_id)
        sites.setdefault(row.place_id, row.source_snapshot)
    for place, accounts in groups.items():
        site = sites[place]
        if len(accounts) < 5 or site.get("lat") is None or site.get("lon") is None:
            continue
        lat, lon = site["lat"], site["lon"]
        if any(distance_m(lat, lon, z.lat, z.lon) < 90 for z in known):
            continue
        leads = [lead for lead in leads if lead["name"] or
                 distance_m(lat, lon, lead["lat"], lead["lon"]) >= 90]
        leads.append(dict(lat=lat, lon=lon, reason="Repeated parking reports",
                          load=repeated_load(observations[place]), name=site.get("name") or ""))
    return leads
