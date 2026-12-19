from datetime import timedelta
import pytest
from pydantic import ValidationError
from app.db import Zone, ParkingTerms, now
from app.main import zone_payload
from app.schemas import TermsInput


def terms(**changes):
    return {'access':'public','price_kind':'paid','amount':20,'unit':'hour','currency':'INR', 'operating_hours':'Check official posted hours','restrictions':'No overnight parking','source':'SIMULATED test authority', 'verified_at':(now()-timedelta(hours=1)).isoformat(),'valid_until':(now()+timedelta(hours=1)).isoformat(),**changes}


def test_free_is_never_assumed_from_missing_price():
    with pytest.raises(ValidationError):
        TermsInput(**terms(amount=None))
    with pytest.raises(ValidationError):
        TermsInput(**terms(price_kind='free'))
    assert TermsInput(**terms(price_kind='unknown',amount=None,unit=None)).price_kind == 'unknown'


def test_tariffs_expire_without_becoming_free(client):
    with client.factory() as db:
        z=Zone(name='SIMULATED terms fixture',mode='live',lat=21,lon=79,vehicles=['car'])
        db.add(z)
        db.flush()
        db.add(ParkingTerms(zone_id=z.id,terms=terms()))
        db.commit()
        assert zone_payload(db,z)['pricing_label'].startswith('INR 20 / hour')
        later=zone_payload(db,z,now()+timedelta(hours=2))
        assert later['pricing'] is None
        assert later['pricing_label']=='Unknown — no verified tariff'
        assert later['legal_status']!='approved'


@pytest.mark.parametrize('access',['private','reserved','restricted','prohibited'])
def test_active_access_restrictions_override_approval(client,access):
    from test_safety import inventory,recommendations
    zone_id=inventory(client)
    with client.factory() as db:
        db.add(ParkingTerms(zone_id=zone_id,terms=terms(access=access)))
        db.commit()
    assert recommendations(client)==[]
    assert client.get(f'/api/v1/parking-zones/{zone_id}').json()['legal_status']==access


def test_terms_admin_api_rejects_unauthenticated_updates(client):
    assert client.put('/api/v1/admin/parking-zones/unknown/terms',json=terms()).status_code==401
