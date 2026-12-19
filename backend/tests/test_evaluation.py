from datetime import timedelta
import pytest
from app.db import now
from app.evaluation import evaluate


def records():
    at=now()-timedelta(days=1)
    return [{'zone_id':'TEST','timestamp':(at+timedelta(minutes=i)).isoformat(),'capacity':40,'occupied':20,'provenance':'TEST fixture','synthetic':'true'} for i in range(20)]


def test_chronological_evaluation_rejects_synthetic_field_claims():
    with pytest.raises(ValueError,match='Synthetic'):
        evaluate(records())
    report=evaluate(records(),True)
    assert report['mode']=='SIMULATED'
    assert report['zones']['TEST']['training_end'] < report['zones']['TEST']['test_start']
    assert report['zones']['TEST']['mae']==0


def test_holdout_not_used_for_fitting():
    rows=records()
    base=evaluate(rows,True)['zones']['TEST']
    for r in rows[14:]:
        r['occupied']=40
    report=evaluate(rows,True)['zones']['TEST']
    assert base['mae']==0 and report['mae']==20


def test_duplicate_timestamp_and_missing_provenance_rejected():
    rows=records()
    rows[0]['timestamp']=rows[1]['timestamp']
    with pytest.raises(ValueError,match='distinct'):
        evaluate(rows,True)
    rows=records()
    rows[0]['provenance']=''
    with pytest.raises(ValueError,match='provenance'):
        evaluate(rows,True)
