from datetime import datetime, timezone
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, allow_inf_nan=False)


class Credentials(Input):
    email: str = Field(min_length=5, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str = Field(min_length=12, max_length=128)


class Point(Input):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Recommend(Point):
    lane: Literal['All lanes', 'Sitabuldi', 'Dharampeth', 'Sadar'] | None = None
    mode: Literal['live', 'demo'] = 'live'
    vehicle: Literal['car', 'two_wheeler'] = 'car'
    radius_m: float = Field(default=5000, gt=0, le=50000)
    price: Literal['any', 'free', 'paid', 'unknown'] = 'any'
    access: Literal['any', 'public', 'customer_only', 'private', 'reserved', 'restricted', 'prohibited', 'unknown'] = 'any'
    availability: Literal['any', 'likely_available', 'limited', 'full', 'unknown'] = 'any'
    customer: bool = False
    sort: Literal['distance', 'recommendation', 'route_convenience'] = 'distance'
    walking_limit_m: int | None = Field(default=None, ge=1, le=10000)


class ZoneInput(Point):
    name: str = Field(min_length=1, max_length=160)
    mode: Literal['live', 'demo'] = 'live'
    vehicles: list[Literal['car', 'two_wheeler']] = Field(min_length=1, max_length=2)
    legal_status: Literal['approved', 'unverified', 'prohibited', 'suspended']
    source: str = Field(min_length=1, max_length=500)
    verified_at: datetime
    valid_until: datetime
    capacity: int | None = Field(default=None, ge=1, le=100000)
    capacity_source: str | None = Field(default=None, max_length=500)

    @model_validator(mode='after')
    def dates(self):
        if self.verified_at.tzinfo is None or self.valid_until.tzinfo is None:
            raise ValueError('Timezone required')
        if self.verified_at > datetime.now(timezone.utc) or self.valid_until <= self.verified_at:
            raise ValueError('Invalid authorization dates')
        if self.capacity is not None and not self.capacity_source:
            raise ValueError('Capacity requires independent provenance')
        if self.mode == 'live' and 'DEMO' in self.name.upper():
            raise ValueError('Synthetic records cannot enter live inventory')
        return self


class CountInput(Input):
    occupied: int = Field(ge=0)
    acquired_at: datetime
    source: str = Field(min_length=1, max_length=500)
    license: str = Field(min_length=1, max_length=300)
    reliability: float = Field(gt=0, le=1)

    @field_validator('acquired_at')
    @classmethod
    def past(cls, value):
        if value.tzinfo is None or value > datetime.now(timezone.utc):
            raise ValueError('Observation must be timezone-aware and not from the future')
        return value


class Event(Point):
    zone_id: UUID | None = None
    id: UUID
    timestamp: datetime
    accuracy: float = Field(gt=0, le=10000)

    @field_validator('timestamp')
    @classmethod
    def current(cls, value):
        at = datetime.now(timezone.utc)
        if value.tzinfo is None or value > at or (at-value).total_seconds() > 86400:
            raise ValueError('Event must be within the past 24 hours and timezone-aware')
        return value


class ConsentInput(Input):
    granted: bool


class FeedbackInput(Input):
    zone_id: UUID
    category: Literal['availability', 'access', 'obstruction', 'location', 'restrictions', 'pricing', 'other']
    message: str = Field(min_length=3, max_length=1000)


class ImagerySearch(Input):
    bbox: list[float] = Field(min_length=4, max_length=4)
    days: int = Field(default=30, ge=1, le=365)

    @field_validator('bbox')
    @classmethod
    def valid_bbox(cls, b):
        if not (-180 <= b[0] < b[2] <= 180 and -90 <= b[1] < b[3] <= 90):
            raise ValueError('Expected west,south,east,north bbox')
        if (b[2]-b[0])*(b[3]-b[1]) > 4:
            raise ValueError('Area too large for interactive search')
        return b


class RouteInput(Input):
    start: Point
    end: Point


class PlaceSearch(Point):
    query: str = Field(min_length=2,max_length=200)


class RasterSearch(ImagerySearch):
    @model_validator(mode='after')
    def bounded_area(self):
        if (self.bbox[2]-self.bbox[0]) > .02 or (self.bbox[3]-self.bbox[1]) > .02:
            raise ValueError('Raster AOI must be at most .02 degrees per side')
        return self


class TermsInput(Input):
    access: Literal['public', 'customer_only', 'private', 'reserved', 'restricted', 'prohibited', 'unknown']
    price_kind: Literal['free', 'paid', 'unknown']
    amount: float | None = Field(default=None, gt=0, le=100000)
    currency: Literal['INR'] = 'INR'
    unit: Literal['hour', 'day', 'entry'] | None = None
    operating_hours: str = Field(min_length=1, max_length=300)
    restrictions: str = Field(max_length=1000)
    source: str = Field(min_length=5, max_length=500)
    verified_at: datetime
    valid_until: datetime

    @model_validator(mode='after')
    def verify_terms(self):
        at = datetime.now(timezone.utc)
        if self.verified_at.tzinfo is None or self.valid_until.tzinfo is None or self.verified_at > at or self.valid_until <= self.verified_at:
            raise ValueError('Terms require timezone-aware verification and expiry dates')
        if self.price_kind == 'paid' and (self.amount is None or self.unit is None):
            raise ValueError('Paid parking requires a verified amount and tariff unit')
        if self.price_kind != 'paid' and (self.amount is not None or self.unit is not None):
            raise ValueError('Do not attach a paid tariff to free or unknown parking')
        return self


class HoursSlot(Input):
    start: str = Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    end: str = Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$')

    @model_validator(mode='after')
    def distinct(self):
        if self.start == self.end:
            raise ValueError('Equal hours are ambiguous; use always_open')
        return self


class OpeningHours(Input):
    timezone: Literal['Asia/Kolkata'] = 'Asia/Kolkata'
    kind: Literal['always_open', 'scheduled', 'unknown']
    weekly: dict[str, list[HoursSlot]] = Field(default_factory=dict)
    exceptions: dict[str, list[HoursSlot]] = Field(default_factory=dict)

    @model_validator(mode='after')
    def valid_schedule(self):
        from datetime import date
        if any(k not in list('0123456') or len(v)>8 for k,v in self.weekly.items()):
            raise ValueError('Use weekday keys 0–6 (Monday–Sunday), at most 8 intervals per day')
        if len(self.exceptions)>366:
            raise ValueError('Too many schedule exceptions')
        for key, slots in self.exceptions.items():
            if date.fromisoformat(key).isoformat() != key:
                raise ValueError('Use YYYY-MM-DD exception dates')
            if len(slots)>8:
                raise ValueError('Too many daily intervals')
        if self.kind != 'scheduled' and (self.weekly or self.exceptions):
            raise ValueError('Only scheduled hours may include intervals')
        return self


class InventoryRecord(Input):
    zone: ZoneInput
    evidence_reference: str = Field(min_length=5, max_length=500)
    evidence_notes: str = Field(default='', max_length=1000)
    external_id: str | None = Field(default=None, min_length=1, max_length=160)
    access: Literal['public', 'customer_only', 'private', 'reserved', 'restricted', 'prohibited', 'unknown']
    hours: OpeningHours
    terms: TermsInput | None = None

    @model_validator(mode='after')
    def coherent(self):
        if self.zone.mode != 'live':
            raise ValueError('Administrator inventory workflow accepts live records only')
        if self.terms and self.terms.access != self.access:
            raise ValueError('Tariff access must match permission access category')
        return self


class InventoryUpdate(InventoryRecord):
    revision: int = Field(ge=1)


class ImportInput(Input):
    format: Literal['csv', 'geojson']
    content: str = Field(min_length=1, max_length=60000)
    commit: bool = False


class ArrivalInput(Input):
    outcome: Literal['arrived', 'parked', 'full', 'inaccessible', 'left']
