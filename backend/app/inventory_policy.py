"""Independent legal/access/schedule eligibility. All times use the source's timezone."""

from datetime import timedelta
from zoneinfo import ZoneInfo
from .domain import legal, parse_time


def open_at(hours, at):
    if not hours or hours.get("kind") == "unknown":
        return None
    if hours["kind"] == "always_open":
        return True
    local = at.astimezone(ZoneInfo(hours["timezone"]))
    minute = local.hour * 60 + local.minute

    def intervals(date):
        key = date.isoformat()
        if key in hours.get("exceptions", {}):
            return hours["exceptions"][key]
        return hours.get("weekly", {}).get(str(date.weekday()), [])

    def value(s):
        h, m = map(int, s.split(":"))
        return h * 60 + m

    today = local.date()
    # An explicit closed-day exception overrides overnight carry-in.
    if today.isoformat() in hours.get("exceptions", {}) and not intervals(today):
        return False
    for slot in intervals(today):
        start, end = value(slot["start"]), value(slot["end"])
        if (start < end and start <= minute < end) or (start > end and minute >= start):
            return True
    for slot in intervals(today - timedelta(days=1)):
        start, end = value(slot["start"]), value(slot["end"])
        if start > end and minute < end:
            return True
    return False


def eligibility(zone, auth, profile, vehicle, at, customer=False):
    if not legal(zone, auth, vehicle, at):
        return False, "Authorization expired, unverified, prohibited, suspended or vehicle incompatible"
    if zone.mode == "demo" and not profile:
        return True, "SIMULATED authorization and compatibility"
    if not profile or profile.get("deleted"):
        return False, "Operating/access evidence not verified"
    if not profile.get("evidence_reference"):
        return False, "Permission evidence missing"
    access = profile.get("access", "unknown")
    if access == "customer_only" and not customer:
        return False, "Customer-only access requires confirmation"
    if access not in ("public", "customer_only"):
        return False, "Access is private, reserved, restricted, prohibited or unknown"
    opened = open_at(profile.get("hours"), at)
    if opened is not True:
        return False, "Closed now" if opened is False else "Opening hours unknown"
    return True, "Current permission, vehicle compatibility, access and opening hours verified"


def current_terms(record, at):
    if record and parse_time(record["verified_at"]) <= at < parse_time(record["valid_until"]):
        return record
    return None
