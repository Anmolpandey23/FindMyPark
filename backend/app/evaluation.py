"""Offline chronological evaluation. Requires independently measured occupancy records.

CLI input is CSV: zone_id,timestamp,capacity,occupied,provenance,synthetic.
Synthetic input must explicitly opt into simulation. Never reports field accuracy.
"""
import argparse
import csv
import json
import math
from collections import defaultdict
from .domain import parse_time


def evaluate(rows, allow_synthetic=False):
    if len(rows) < 10:
        raise ValueError('At least 10 independently measured records are required')
    zones = defaultdict(list)
    for row in rows:
        if not row.get('provenance'):
            raise ValueError('Ground truth provenance is mandatory')
        if str(row.get('synthetic', '')).lower() not in ('false', '0', 'true', '1'):
            raise ValueError('Explicit synthetic flag is mandatory')
        if str(row['synthetic']).lower() in ('true', '1') and not allow_synthetic:
            raise ValueError('Synthetic data cannot establish operational accuracy')
        point = {**row, 'time': parse_time(row['timestamp']), 'capacity': int(row['capacity']), 'occupied': int(row['occupied'])}
        if point['capacity'] <= 0 or not 0 <= point['occupied'] <= point['capacity']:
            raise ValueError('Invalid count or capacity')
        zones[row['zone_id']].append(point)
    reports = {}
    for zone, points in zones.items():
        points.sort(key=lambda p:p['time'])
        if len(points) < 10 or len({p['time'] for p in points}) != len(points):
            raise ValueError('Each zone requires >=10 distinct chronological records')
        split = int(len(points)*.7)
        train, test = points[:split], points[split:]
        ratio = sum(p['occupied']/p['capacity'] for p in train)/len(train)
        errors, briers, coverage, pairs = [], [], [], []
        for p in test:
            expected = ratio*p['capacity']
            probability = 1-ratio**p['capacity']
            target = float(p['occupied'] < p['capacity'])
            errors.append(expected-p['occupied'])
            briers.append((probability-target)**2)
            width=1.96*math.sqrt(p['capacity']*ratio*(1-ratio))
            coverage.append(max(0, expected-width) <= p['occupied'] <= min(p['capacity'], expected+width))
            pairs.append((probability,target))
        ece=0
        for index in range(10):
            bucket=[(p,y) for p,y in pairs if min(9,int(p*10))==index]
            if bucket:
                ece+=len(bucket)/len(pairs)*abs(sum(p for p,_ in bucket)/len(bucket)-sum(y for _,y in bucket)/len(bucket))
        reports[zone]={'mae':sum(abs(e) for e in errors)/len(errors),'rmse':math.sqrt(sum(e*e for e in errors)/len(errors)),
                       'brier_score':sum(briers)/len(briers),'expected_calibration_error':ece,
                       'prediction_interval_coverage':sum(coverage)/len(coverage),
                       'train_count':len(train),'test_count':len(test),'training_end':train[-1]['timestamp'],'test_start':test[0]['timestamp']}
    return {'model_version':'historical-ratio-baseline-v1','split':'chronological 70/30 per zone; test never used for fitting',
            'mode':'SIMULATED' if allow_synthetic else 'ground_truth_evaluation','zones':reports,
            'limitations':['Not a forecast-horizon validation','No unseen-zone generalization measured','No field accuracy claim without provenance review']}


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('csv')
    parser.add_argument('--allow-synthetic',action='store_true')
    args=parser.parse_args()
    with open(args.csv) as source:
        print(json.dumps(evaluate(list(csv.DictReader(source)),args.allow_synthetic),indent=2))
