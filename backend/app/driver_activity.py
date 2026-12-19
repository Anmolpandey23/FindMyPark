"""Short-lived, account-deduplicated hints. Never write observations or rankings."""
from datetime import timedelta
from collections import defaultdict
from sqlalchemy import select
from .db import ExternalCache
from .domain import parse_time


def group_signals(db, at):
    groups=defaultdict(list)
    rows=db.scalars(select(ExternalCache).where(
        ExternalCache.key.like('signal:%'),
        ExternalCache.fetched_at>(at-timedelta(minutes=10)).isoformat(),
        ExternalCache.fetched_at<=at.isoformat()))
    for row in rows:
        groups[row.payload['zone_id']].append(row)
    return groups


def summarize(rows, counts=None, baseline=None):
    trends=[]
    for state in ('parked','left'):
        times=sorted([parse_time(r.fetched_at) for r in rows if r.payload['state']==state],reverse=True)
        if len(times)>=3:
            trends.append({'state':state,'until':(times[2]+timedelta(minutes=10)).isoformat()})
    result={'trends':trends,'estimate':None}
    if not counts or counts['status'] not in ('fresh','stale') or counts['age_seconds']>=600 or not baseline:
        return result
    capacity=counts['capacity']
    if baseline.reliability<.9 or not 0<=baseline.occupied<=capacity:
        return result
    # Compare each driver's state at the measured baseline with their last
    # transition. A return to the original state cancels that driver's delta.
    observed=parse_time(counts['observed_at'])
    adjustments=[]
    for row in rows:
        after=[event for event in row.payload.get('transitions',[])
               if parse_time(event['at'])>observed]
        if not after:
            continue
        if after[0]['state']!=after[-1]['state']:
            adjustments.append(0)
        else:
            adjustments.append(1 if after[-1]['state']=='left' else -1)
    remaining=capacity-baseline.occupied+sum(adjustments)
    if adjustments and 0<=remaining<=capacity:
        result['estimate']={'remaining':remaining,'occupied':capacity-remaining,'capacity':capacity,
                            'until':(observed+timedelta(minutes=10)).isoformat(),
                            'baseline_at':counts['observed_at']}
    return result


def evaluate_update(db, zone_id, capacity, previous, stamp, occupied):
    """Compare post-baseline transitions with the next feed count, before rebasing."""
    from .db import CountEvidence
    from .counts import measured
    if not previous:
        return None
    proof = db.get(CountEvidence, previous.id)
    at = parse_time(stamp)
    counts = measured(capacity, [previous], {previous.id: proof}, at)
    prediction = summarize(group_signals(db, at)[zone_id], counts, previous)['estimate']
    if not prediction:
        return None
    return {'gps_error': abs(prediction['occupied']-occupied),
            'unchanged_error': abs(previous.occupied-occupied)}


def calibrate(activity, evidence):
    pairs = [e.data['comparison'] for e in evidence if e and e.data.get('comparison')][:30]
    if not pairs:
        return
    n = len(pairs)
    gps = sum(x['gps_error'] for x in pairs)
    unchanged = sum(x['unchanged_error'] for x in pairs)
    paused = n >= 5 and gps > unchanged
    activity['validation'] = dict(samples=n, gps_mae=round(gps/n,2),
                                  baseline_mae=round(unchanged/n,2), paused=paused)
    if paused:
        activity['estimate'] = None
