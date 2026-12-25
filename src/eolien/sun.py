"""Position du soleil et de l'ombre du moyeu."""
from __future__ import annotations

import math
from datetime import UTC, datetime

import cv2
import numpy as np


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
        c, g = (self.size - 1) / 2, self.out
        o, dx, dy = self.ground(-c * g, self.height + c * g), self.right * g / self.gsd, -self.up * g * self.cot / self.gsd
        su, sv = (0.4 * r if r > 1.05 else 0.0 for r in (g * self.cot / self.gsd, g / self.gsd))  # filtre anti-repliement, dans les axes de la vue
        if su or sv:
            r = int(math.ceil(2.5 * max(su, sv)))
            x, y = np.meshgrid(np.arange(-r, r + 1), np.arange(-r, r + 1))
            k = np.exp(-0.5 * (((x * self.up[0] + y * self.up[1]) / max(su, 0.3)) ** 2 + ((x * self.right[0] + y * self.right[1]) / max(sv, 0.3)) ** 2))
            img = cv2.filter2D(img, -1, (k / k.sum()).astype(np.float32), borderType=cv2.BORDER_REFLECT)
        M = np.float32([[dx[0], dy[0], o[0]], [dx[1], dy[1], o[1]]])
        return cv2.warpAffine(img, M, (self.size, self.size), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)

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
