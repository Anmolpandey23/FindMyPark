"""Parking services at published venues. Never infer an entrance or map an adjacent lot."""
from . import facilities,nagpur_places
from .db import ExternalCache,now
from .domain import distance_m,parse_time

# Terminal reference from OSM via Photon. VR centre point from the operator map.
VENUES={
    'nagpur-airport-zone-03':(21.0909079,79.0546789,'https://upload.wikimedia.org/wikipedia/commons/0/03/NagpurAirport.JPG'),
    'vr-nagpur-parking':(21.1330092,79.0967265,'https://vrnagpur.com/UploadFile/homeBanners/nagpur-facade-pic1.jpg'),
}


def location(ident):
    if ident.startswith('venue-'):
        p=nagpur_places.PLACES.get(ident[6:])
        if p:
            return p['lat'],p['lon'],p['name']
    for f in facilities.FACILITIES:
        if ident=='venue-'+f['id'] and f['id'] in VENUES:
            return (*VENUES[f['id']][:2],f['name'])


def nearby(db,lat,lon,radius,vehicle):
    result=[]
    for f in facilities.FACILITIES:
        if f['id'] not in VENUES:
            continue
        y,x,photo=VENUES[f['id']]
        distance=distance_m(lat,lon,y,x)
        if distance>radius or (f['vehicles'] and vehicle not in f['vehicles']):
            continue
        cached=db.get(ExternalCache,'facility:'+f['id'])
        info=facilities.payload(f,cached.payload if cached else None)
        check=info['source_check']
        if check['status']!='source_checked' or info['source_check_stale'] or not info['review_current']:
            continue
        rows=check.get('tariff_rows') or []
        rates=[{'duration':r['duration'],'amount':r[vehicle+'_inr'],'additional':r['additional']} for r in rows]
        stamp=check['checked_at']
        if (now()-parse_time(stamp)).total_seconds()>facilities.PRICE_INTERVAL+120:
            rates=[]
        source=f['sources'][0]['url']
        result.append(dict(id='venue-'+f['id'],mode='live',label='Operator-listed parking',name=f['name'],
            official_name=f['name'],lat=y,lon=x,distance_m=round(distance),vehicles=f['vehicles'],
            access=f['access'],source=f['operator'],source_url=source,legal_status='unverified',
            capacity=None,operating_hours=f['parking_hours'],occupancy={'state':'Unknown'},
            pricing_label=f"₹{rates[0]['amount']} · under 3 hours" if rates else 'Check with operator',
            pricing=dict(price_kind='paid',source=source,verified_at=stamp,valid_until=f['review_due_at']) if rates else None,
            venue=dict(categories=["Mall" if f["id"]=="vr-nagpur-parking" else "Airport"],photo=photo,address=f['address'],note=f['location_note'],checked=stamp,rates=rates,
                       directions=f['directions_url'],price_note=info['price_note'] if rates else 'Check the operator for current rates.')))
    return result
