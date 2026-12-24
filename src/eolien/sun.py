"""Position du soleil et de l'ombre du moyeu."""
from __future__ import annotations

import math
from datetime import UTC, datetime


def parse_time(t):
    """Date ISO 8601. Sans fuseau, elle est lue comme UTC, ce que donnent les fournisseurs d'images."""
    d = datetime.fromisoformat(str(t).strip().replace("Z", "+00:00"))
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def sun(t, lon, lat):
    """Azimut et hauteur du soleil (degrés), formules de l'Astronomical Almanac, ~0,01°."""
    n = (t - datetime(2000, 1, 1, 12, tzinfo=UTC)).total_seconds() / 86400
    g, L = math.radians(357.528 + 0.9856003 * n), 280.460 + 0.9856474 * n
    lam = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 4e-7 * n)
    ra, dec = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam)), math.asin(math.sin(eps) * math.sin(lam))
    h = math.radians((18.697374558 + 24.06570982441908 * n) * 15 + lon) - ra
    f = math.radians(lat)
    el = math.asin(math.sin(f) * math.sin(dec) + math.cos(f) * math.cos(dec) * math.cos(h))
    az = math.atan2(-math.sin(h), math.tan(dec) * math.cos(f) - math.sin(f) * math.cos(h))
    return math.degrees(az) % 360, math.degrees(el)


def shadow_shift(sun_azimuth, sun_elevation, height):
    """Décalage (est, nord), en mètres, de l'ombre d'un point à ``height`` m au-dessus d'un sol plat."""
    d, a = height / math.tan(math.radians(sun_elevation)), math.radians(sun_azimuth + 180)
    return d * math.sin(a), d * math.cos(a)
