"""Conservative domain logic. No GPS event is used as an occupancy count."""
import math
from datetime import datetime, timezone


def parse_time(value):
    value = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace('Z', '+00:00'))
    if value.tzinfo is None:
        raise ValueError('Timezone is required')
    return value.astimezone(timezone.utc)


def distance_m(lat1, lon1, lat2, lon2):
    a, b = math.radians(lat1), math.radians(lat2)
    h = math.sin((b-a)/2)**2 + math.cos(a)*math.cos(b)*math.sin(math.radians(lon2-lon1)/2)**2
    return 6371000 * 2 * math.asin(min(1, math.sqrt(h)))


def legal(zone, auth, vehicle, at):
    return bool(not zone.suspended and vehicle in zone.vehicles and auth and auth.status == 'approved'
                and auth.source.strip() and parse_time(auth.verified_at) <= at < parse_time(auth.valid_until))


def estimate(capacity, observations, at):
    result = dict(state='Unknown', expected_occupied=None, expected_vacant=None,
                  vacancy_probability=None, full_probability=None, interval=None,
                  confidence=None, confidence_kind='uncalibrated evidence score, not accuracy',
                  model_version='recency-count-baseline-v1', prediction_timestamp=at.isoformat(),
                  horizon_minutes=0, source_breakdown=[], last_observation=None)
    valid = [o for o in observations if parse_time(o.acquired_at) <= at]
    if not capacity or capacity.spaces <= 0 or not valid:
        return result
    latest = max(valid, key=lambda o: parse_time(o.acquired_at))
    age = (at-parse_time(latest.acquired_at)).total_seconds()
    confidence = latest.reliability * math.exp(-age/1800)
    result.update(last_observation=latest.acquired_at, confidence=round(confidence, 4),
                  source_breakdown=[{'source': latest.source, 'acquired_at': latest.acquired_at, 'license': latest.license}])
    if age > 3600 or confidence < .2 or latest.occupied > capacity.spaces:
        return result
    n = capacity.spaces
    # Laplace-smoothed count ratio. Binomial independence is an unvalidated assumption.
    p = (latest.occupied+1)/(n+2)
    occupied = n*p
    width = min(n, 1.96*math.sqrt(n*p*(1-p)) + n*(1-confidence))
    full = p**n
    vacancy = 1-full
    state = 'Likely full' if occupied/n >= .95 else ('Limited availability' if occupied/n >= .8 else 'Likely available')
    result.update(state=state, expected_occupied=round(occupied, 1), expected_vacant=round(n-occupied, 1),
                  occupancy_percentage=round(100*p, 1), vacancy_probability=round(min(.9999, vacancy), 4), full_probability=round(max(.0001, full), 4),
                  interval=[round(max(0, occupied-width), 1), round(min(n, occupied+width), 1)],
                  interval_kind='heuristic occupied-space range; coverage unvalidated', evidence_kind='estimated from counted observation')
    return result


def movement(previous, current):
    if current.accuracy > 50:
        return 'uncertain movement: poor GPS accuracy'
    if previous:
        elapsed = (parse_time(current.timestamp)-parse_time(previous.timestamp)).total_seconds()
        if elapsed <= 0:
            return 'uncertain movement: out of order'
        distance = distance_m(previous.lat, previous.lon, current.lat, current.lon)
        if distance/elapsed > 70:
            return 'uncertain movement: impossible jump'
        if distance <= max(current.accuracy, previous.accuracy):
            return 'stationary or GPS drift; parking unconfirmed'
    return 'movement observed; parking unconfirmed'


def imagery_task(resolution, cloud):
    if cloud is None or resolution is None:
        return {'status': 'insufficient_metadata', 'allowed_task': None}
    if cloud > 40:
        return {'status': 'unusable_cloud_coverage', 'allowed_task': None}
    return {'status': 'awaiting_validated_model', 'allowed_task': 'broad_land_use' if resolution > .5 else 'detailed_analysis_eligible',
            'legal_status': 'unknown', 'bay_detection_performed': False}
