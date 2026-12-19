"""Measured counts are snapshots, never predictions or automatic GPS adjustments."""
from datetime import timedelta
from .domain import parse_time

FRESH_SECONDS = 120


def measured(capacity, observations, evidence, at):
    result = {'status':'unknown', 'occupied':None, 'remaining':None, 'capacity':capacity.spaces if capacity else None,
              'observed_at':None, 'valid_until':None, 'source':None, 'kind':None, 'age_seconds':None,
              'scope':'Whole zone; all permitted vehicle types combined', 'freshness_seconds':FRESH_SECONDS}
    valid = [o for o in observations if parse_time(o.acquired_at) <= at]
    if not capacity or not valid:
        return result
    latest = max(valid, key=lambda o:(parse_time(o.acquired_at),parse_time(o.ingested_at),o.id))
    record = evidence.get(latest.id)
    if not record:
        return result
    data = record.data
    age = (at-parse_time(latest.acquired_at)).total_seconds()
    expiry = parse_time(latest.acquired_at) + timedelta(seconds=FRESH_SECONDS)
    result.update(observed_at=latest.acquired_at,valid_until=expiry.isoformat(),source=latest.source,kind=data['kind'],age_seconds=round(age,1))
    if data['capacity'] != capacity.spaces or data['capacity_verified_at'] != capacity.verified_at:
        result['status']='capacity_changed'
    elif age >= FRESH_SECONDS:
        result['status']='stale'
    elif latest.reliability < .9 or not 0 <= latest.occupied <= capacity.spaces:
        result['status']='insufficient_quality'
    else:
        result.update(status='fresh',occupied=latest.occupied,remaining=capacity.spaces-latest.occupied)
    return result


def evidence_data(capacity, kind):
    return {'kind':kind, 'capacity':capacity.spaces, 'capacity_verified_at':capacity.verified_at}
