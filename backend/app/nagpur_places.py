"""Named parking evidence. Coordinates reference a venue or area, never a surveyed entrance."""
from urllib.parse import quote
from .domain import distance_m

CITY='https://www.thehitavada.com/Encyc/2026/6/16/parking-crisis-in-nagpur.html'
METRO='https://timesofindia.indiatimes.com/city/nagpur/nagpur-metros-parking-woes-3200-spots-for-one-lakh-riders/articleshow/116608826.cms'
WEST='https://thelivenagpur.com/2026/10/22/nagpur-railway-station-opens-mass-underground-parking-facility-at-west-gate/'
PARKPLUS='https://parkplus.io/p/nagpur/glocal-square-mall'
SITA='https://thelivenagpur.com/2025/05/21/sitabuldi-multi-level-parking-now-open-commissioner-orders-encroachment-free-zone/'
ITWARI='https://timesofindia.indiatimes.com/city/nagpur/robotic-facility-to-ease-parking-woes-in-itwari/articleshow/123418683.cms'
BOTH=['car','two_wheeler']
BIKE=['two_wheeler']
# Amounts are publication references only. Never expose as live prices or checkout amounts.
PUBLIC_RATE={'date':'16 Jun 2026','car':'₹40','two_wheeler':'₹20','period':'up to four hours','source':CITY}
RAIL_RATE={'date':'22 Oct 2026','car':'₹50–100','two_wheeler':'₹10–35','period':'depending on duration','source':WEST}


def node(n):
    return 'https://www.openstreetmap.org/node/'+str(n)


PLACES={
 'glocal':dict(name='Glocal Square Mall · Sitabuldi Interchange parking',categories=['Mall','Metro'],
    address='Sitabuldi, Nagpur',lat=21.1426,lon=79.0824,vehicles=BOTH,source=METRO,
    pin='https://www.rerainspector.com/projects/1046/P50500011388',booking=PARKPLUS,
    photo='https://upload.wikimedia.org/wikipedia/commons/a/a7/Sitabuldi_metro_station.jpg',
    caption='Sitabuldi Metro station · Santosh4118',credit='https://commons.wikimedia.org/wiki/File:Sitabuldi_metro_station.jpg',
    license='https://creativecommons.org/licenses/by-sa/4.0/'),
 'eternity':dict(name='Eternity Mall · Underground parking',categories=['Mall'],
    address='Variety Square, Sitabuldi, Nagpur',lat=21.143116,lon=79.0802282,vehicles=[],
    source='https://www.district.in/movies/moviemax-eternity-nagpur-CD27031',pin='https://www.openstreetmap.org/way/463506601'),
 'jaswant':dict(name='Jaswant Tuli Mall · Visitor parking',categories=['Mall'],
    address='Kamptee Road, Indora, Nagpur',lat=21.17294,lon=79.10032,vehicles=[],
    source='https://www.district.in/movies/inox-jaswant-tuli-mall-kamptee-road-nagpur-CD1029912',
    pin='https://india.worldplaces.me/review/121634663-jaswant-tuli-mall.html'),
 'zero-mile':dict(name='Zero Mile Freedom Park Metro · Two-wheeler parking',categories=['Metro'],
    address='Zero Mile Freedom Park, Nagpur',lat=21.1466946,lon=79.0806347,vehicles=BIKE,source=METRO,pin=node(11368300688)),
 'prajapati':dict(name='Prajapati Nagar Metro · Two-wheeler parking',categories=['Metro'],
    address='Prajapati Nagar, Nagpur',lat=21.1501485,lon=79.148823,vehicles=BIKE,source=METRO,pin=node(7944687085)),
 'chitaroli':dict(name='Chitaroli Square Metro · Two-wheeler parking',categories=['Metro'],
    address='Chitaroli Square, Nagpur',lat=21.1496469,lon=79.110395,vehicles=BIKE,source=METRO,pin=node(7944685774)),
 'sitabuldi-plaza':dict(name='Sitabuldi Multi-Level Parking',categories=['Public'],address='Super Market area, Main Road, Sitabuldi',
    lat=21.1452065,lon=79.0827153,vehicles=BOTH,source=SITA,rate=PUBLIC_RATE,area=True,
    pin='https://in.near-place.com/apna-bhandar-super-market-area-main-road-sitabuldi-nagpur/pl',
    photo='https://thelivenagpur.com/wp-content/uploads/2025/05/01-1.webp',caption='Sitabuldi coverage · The Live Nagpur',credit=SITA),
 'itwari':dict(name='Itwari · Anaj Bazar Multi-Level Parking',categories=['Public'],address='Anaj Bazar, Itwari, Nagpur',
    lat=21.156725,lon=79.106652,vehicles=BOTH,source=ITWARI,rate=PUBLIC_RATE,area=True,
    pin='https://in.near-place.com/shahu-sons-1w-poha-oli-anaj-bazar-itwari-nagpur/pl'),
 'maskasath':dict(name='Maskasath · Tabla Market Chowk Multi-Level Parking',categories=['Public'],
    address='Near Orange City Water office, Tabla Market Chowk, Maskasath',lat=21.157114,lon=79.108348,
    vehicles=BOTH,source=CITY,rate=PUBLIC_RATE,area=True,
    pin='https://in.near-place.com/jewelry_store-nearby-jai-traders-bohra-masjid-gali-maskasath-road-tabla-market-opposite-shivsena-office-police-chowki-hansapuri-nagpur'),
 'nagpur-west':dict(name='Nagpur Junction · West Gate underground parking',categories=['Rail'],
    address='West Gate, Nagpur Junction railway station',lat=21.1523731,lon=79.0882365,
    vehicles=BOTH,source=WEST,rate=RAIL_RATE,pin=node(13360738966),
    photo='https://thelivenagpur.com/wp-content/uploads/2026/10/Nagpur-Railway-Station-Opens-Mass-Underground-Parking-Facility-at-West-Gate.webp',
    caption='West Gate coverage · The Live Nagpur',credit=WEST),
 'ajni':dict(name='Ajni Railway Station parking',categories=['Rail'],address='Ajni railway station, Nagpur',
    lat=21.1269226,lon=79.0825751,vehicles=[],source='https://www.marketsstations.com/ajni-railway-station/',pin=node(297649087)),
}


def nearby(lat,lon,radius,vehicle):
    result=[]
    for slug,p in PLACES.items():
        distance=distance_m(lat,lon,p['lat'],p['lon'])
        if distance>radius or (p['vehicles'] and vehicle not in p['vehicles']):
            continue
        rate=p.get('rate')
        label=f"{rate[vehicle]} · reported {rate['date']}" if rate else 'Current price unavailable'
        note='No current operator tariff. Confirm posted rates before parking.'
        if rate:
            note=f"Reported {rate['date']}: {rate[vehicle]} {rate['period']}. Confirm the current tariff on site."
        area=p.get('area',False)
        venue=dict(photo=p.get('photo'),caption=p.get('caption'),credit=p.get('credit'),license=p.get('license'),
                   address=p['address'],categories=p['categories'],checked='2026-12-19',
                   rates=[],price_note=note,rateSource=rate['source'] if rate else None,
                   booking=p.get('booking'),pinSource=p['pin'],reported=True,
                   note=('Area marker only. The reference point is a nearby landmark.' if area else 'Venue reference point only.')+
                        ' Parking entrance and current operations are unconfirmed.',
                   directions='https://www.google.com/maps/search/?api=1&query='+quote(p['name']+', Nagpur'))
        result.append(dict(id='venue-'+slug,name=p['name'],official_name=None,mode='live',label='Reported parking',
                           lat=p['lat'],lon=p['lon'],distance_m=round(distance),vehicles=p['vehicles'],
                           access='unknown',source='Published parking report',source_url=p['source'],
                           legal_status='unverified',capacity=None,operating_hours='Unknown',occupancy={'state':'Unknown'},
                           pricing_label=label,pricing=None,venue=venue))
    return result
