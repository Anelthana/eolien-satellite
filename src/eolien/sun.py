"""Position du soleil et de l'ombre du moyeu."""
from __future__ import annotations

import math
import re
from datetime import UTC, datetime

import cv2
import numpy as np


DAY = r"(\d{4})-?(\d\d)-?(\d\d)"
WHEN = re.compile(DAY + r"[T _-]?(\d\d):?(\d\d)(?::?(\d\d)(?:[.,]?(\d+))?)?\s*(Z|UTC|[+-]\d\d(?::?\d\d)?)?", re.I)


def parse_time(t):
    """Date et heure ISO 8601, ou collées comme dans les noms de fichiers d'Airbus (202403071732001). Sans fuseau, elles sont lues comme
    UTC, ce que donnent les fournisseurs d'images. Tout le reste est refusé : une heure mal devinée déplacerait l'ombre attendue, et
    une date sans heure, lue comme minuit, placerait le soleil sous l'horizon."""
    text, like = str(t).strip(), "exemple : 2024-03-07T17:32:00Z"
    m = WHEN.fullmatch(text)
    if m is None:
        why = "il manque l'heure de prise de vue (UTC)" if re.fullmatch(DAY, text) else "ce n'est pas une date et une heure lisibles"
        raise ValueError(f"« {text} » : {why} ; {like}")
    *when, part, zone = m.groups()
    try:
        d = datetime(*(int(v or 0) for v in when), int((part or "0")[:6].ljust(6, "0")), tzinfo=UTC)  # type: ignore[misc, arg-type]
        zone = "+00:00" if zone is None or zone.upper() in ("Z", "UTC") else zone
        return d - datetime.strptime(zone.replace(":", "").ljust(5, "0"), "%z").utcoffset()  # type: ignore[operator]
    except ValueError:
        raise ValueError(f"« {text} » : cette date n'existe pas ; {like}") from None


def utc(t):
    """La même date, toujours en UTC et toujours écrite pareil ; None si elle est inconnue."""
    return parse_time(t).isoformat(timespec="seconds").replace("+00:00", "Z") if t else None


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


class SunView:
    """La scène vue depuis le soleil : l'ombre redressée comme la silhouette de la machine.

    Axe vertical : hauteur au-dessus du sol. Axe horizontal : écart en travers des rayons. Le mât est donc toujours vertical, et
    le rotor a la même taille à toute heure. ``foot`` : pied du mât (x, y) en pixels de l'image ; ``sun_azimuth`` compté depuis
    le haut de l'image ; la vue est centrée à ``height`` mètres au-dessus du pied."""

    def __init__(self, gsd, foot, sun_azimuth, sun_elevation, height, size, out_gsd):
        a, t = math.radians(sun_azimuth), 1 / math.tan(math.radians(sun_elevation))
        self.up, self.right = np.array([-math.sin(a), math.cos(a)]), np.array([-math.cos(a), -math.sin(a)])  # en pixels (x, y)
        self.gsd, self.foot, self.cot, self.az = gsd, np.asarray(foot, float), t, sun_azimuth
        self.height, self.size, self.out = height, size, out_gsd

    def ground(self, across, height):
        """Pixel de l'image où tombe l'ombre d'un point situé à ``across`` m de côté et ``height`` m de haut."""
        return self.foot + (height * self.cot * self.up + across * self.right) / self.gsd

    def warp(self, img):
        """Vue redressée. Quand elle est plus grossière que l'image, on échantillonne plus fin, on lisse dans les axes de la vue, puis on
        garde un point sur n : même résultat qu'un filtre anti-repliement sur l'image entière, deux à trois fois plus vite."""
        c, g = (self.size - 1) / 2, self.out
        o, dx, dy = self.ground(-c * g, self.height + c * g), self.right * g / self.gsd, -self.up * g * self.cot / self.gsd
        nx, ny = (2 * math.ceil((r - 1) / 2) + 1 if r > 1.05 else 1 for r in (g / self.gsd, g * self.cot / self.gsd))
        dx, dy = dx / nx, dy / ny
        o = o - dx * (nx // 2) - dy * (ny // 2)
        M = np.float32([[dx[0], dy[0], o[0]], [dx[1], dy[1], o[1]]])
        v = cv2.warpAffine(img, M, (self.size * nx, self.size * ny), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
        if nx * ny > 1:
            kx, ky = (2 * math.ceil(n) + 1 if n > 1 else 1 for n in (nx, ny))  # 2,5 écarts-types
            v = cv2.GaussianBlur(v, (kx, ky), 0.4 * nx, sigmaY=0.4 * ny)[ny // 2::ny, nx // 2::nx].copy()
        return v

    def metres(self, xy):
        """Pixel de la vue -> (écart en travers, hauteur) en mètres."""
        c = (self.size - 1) / 2
        return (xy[0] - c) * self.out, self.height + (c - xy[1]) * self.out

    def pixel(self, across, height):
        c = (self.size - 1) / 2
        return c + across / self.out, c - (height - self.height) / self.out

    def to_image(self, yaw):
        """Azimut lu dans la vue -> azimut dans l'image."""
        return (yaw + self.az + 180) % 360

    def from_image(self, yaw):
        return (yaw - self.az - 180) % 360
