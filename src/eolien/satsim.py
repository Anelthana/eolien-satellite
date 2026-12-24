"""Simulateur « satellite » : ajoute à ``simulator`` ce qui distingue une image satellite THR.

* visée oblique jusqu'à 40° : le moyeu s'écarte du pied du mât de plusieurs dizaines de mètres ;
* faces latérales de la nacelle, visibles et ombrées différemment du toit ;
* pan-sharpening : détail panchromatique, couleur 4 fois plus grossière, franges d'accentuation ;
* décalage temporel entre bandes : les pales en rotation laissent des fantômes colorés ;
* neige et sols très clairs, voile atmosphérique, nuages.

La vérité terrain comprend l'azimut *et* la position du moyeu dans l'image.
"""
from __future__ import annotations

import dataclasses

import cv2
import numpy as np

from .simulator import Turbine, _parts, sample_turbine

SS = 2


def hub_offset(t: Turbine) -> np.ndarray:
    """Position (est, nord) du moyeu dans l'image, en mètres depuis le pied du mât."""
    a, s = np.deg2rad(t.yaw), t.radius / 45.0
    L = t.nacelle[0] if t.nacelle[0] > 0 else 11.0 * s
    f = 0.25 * L + 1.6 * s
    return np.array([np.sin(a), np.cos(a)]) * f + np.array(t.view) * t.hub_h


def _layers(t, n, gsd, offset, lum, roof, k_sun=None):
    """Couches (ombre, couleur prémultipliée, opacité) à la résolution finale."""
    N, g = n * SS, gsd / SS

    def draw(m, kind, P, k, v):
        X, Y = P[:, 0] + P[:, 2] * k[0] + offset[0], P[:, 1] + P[:, 2] * k[1] + offset[1]
        p = np.round(np.stack([N / 2 + X / g, N / 2 - Y / g], 1) * 16).astype(np.int32)
        if kind == "bar":
            cv2.line(m, tuple(map(int, p[0])), tuple(map(int, p[1])), v, max(1, round(0.28 / g)), cv2.LINE_AA, 4)
        else:
            cv2.fillConvexPoly(m, cv2.convexHull(p), v, cv2.LINE_AA, 4)

    parts = _parts(t)
    sh = None
    if k_sun is not None:
        m = np.zeros((N, N), np.uint8)
        for kind, P in parts:
            draw(m, kind, P, k_sun, 255)
        sh = cv2.resize(m, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    parts.sort(key=lambda q: q[1][:, 2].mean() + (5 if q[0] == "nacelle" else 0))
    col, al = np.zeros((N, N), np.uint8), np.zeros((N, N), np.uint8)
    for kind, P in parts:
        draw(col, kind, P, t.view, int(np.clip(lum[kind], 0, 255)))
        draw(al, kind, P, t.view, 255)
        if kind == "nacelle":  # toit : moitié haute de l'enveloppe
            z = P[:, 2]
            top = P[z > (z.min() + z.max()) / 2 + 1e-6]
            if len(top) >= 3:
                draw(col, kind, top, t.view, int(np.clip(roof[0], 0, 255)))
            for c, e, w, v in roof[1]:  # équipements : position, demi-longueur, demi-largeur (relatifs), teinte
                a = np.deg2rad(t.yaw)
                fw, sd = np.array([np.sin(a), np.cos(a), 0]), np.array([np.cos(a), -np.sin(a), 0])
                o = np.array([0, 0, z.max()]) + fw * c * t.nacelle[0]
                draw(col, kind, np.stack([o + fw * p * e * t.nacelle[0] + sd * q * w * t.nacelle[1]
                                          for p, q in ((1, 1), (1, -1), (-1, -1), (-1, 1))]), t.view, int(v))
    pre = cv2.resize(cv2.multiply(col, al, scale=1 / 255.0), (n, n), interpolation=cv2.INTER_AREA).astype(np.float32)
    return sh, pre, cv2.resize(al, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def snow(bg, rng):
    """Blanchit le fond de façon inhomogène (neige, carrière, sol très clair)."""
    n = bg.shape[0]
    m = cv2.resize(rng.random((int(rng.integers(2, 9)),) * 2).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)
    m = np.clip((m - rng.uniform(-0.3, 0.5)) * rng.uniform(1.5, 6), 0, 1)[..., None] * rng.uniform(0.6, 0.97)
    grey = bg.mean(2, keepdims=True)
    return bg * (1 - m) + m * (rng.uniform(215, 252) + (grey - grey.mean()) * rng.uniform(0.05, 0.5))


def clouds(n, rng):
    """Image de nuages : aucun objet lisible."""
    z = sum(cv2.resize(rng.random((k, k)).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC) / k ** 0.6 for k in (2, 4, 8, 16))
    z = (z - z.min()) / (np.ptp(z) + 1e-6)
    return (rng.uniform(90, 200) + z * rng.uniform(15, 90))[..., None] * np.ones(3, np.float32)


def pansharpen(a, b, gsd, rng):
    """Bandes prises à deux instants (``a`` : pan et rouge, ``b`` : vert et bleu), fusionnées par injection de détail."""
    res = rng.uniform(0.3, 0.7)  # résolution native du panchromatique
    s = 4 * res / gsd * 0.42
    ms = cv2.GaussianBlur(np.dstack([b[..., 0], b[..., 1], a[..., 2]]), (0, 0), s)
    pan = cv2.GaussianBlur(a.mean(2), (0, 0), 0.42 * res / gsd)
    pan = pan + rng.uniform(0, 1.6) * (pan - cv2.GaussianBlur(pan, (0, 0), rng.uniform(1.0, 2.2) * res / gsd))
    return ms + (pan - cv2.GaussianBlur(pan, (0, 0), s) * rng.uniform(0.85, 1.0))[..., None] * rng.uniform(0.85, 1.1)


def finish(img, rng):
    """Radiométrie, voile, bruit, JPEG."""
    if rng.random() < 0.25:  # voile atmosphérique
        v = rng.uniform(0.05, 0.4)
        img = img * (1 - v) + v * rng.uniform(150, 235)
    img = 255 * np.clip(img / 255 * rng.uniform(0.75, 1.3) * rng.uniform(0.94, 1.06, 3), 0, 1) ** rng.uniform(0.75, 1.3)
    img = np.clip(img + rng.normal(0, rng.uniform(0.3, 4), img.shape), 0, 255).astype(np.uint8)
    if rng.random() < 0.5:
        img = cv2.imdecode(cv2.imencode(".jpg", img, [1, int(rng.integers(60, 96))])[1], 1)
    return img


def sample_scene(bg, gsd, rng, base_jitter_m=6.0, margin=0.44):
    """Vignette centrée (à l'erreur de position près) sur le pied du mât.

    Renvoie (image BGR uint8, Turbine, (x, y) du moyeu en pixels)."""
    n = bg.shape[0]
    lim = margin * n * gsd
    while True:
        t = sample_turbine(rng)
        if rng.random() < 0.6:  # visée satellite : franchement oblique
            off, az = np.deg2rad(rng.uniform(5, 40)), rng.uniform(0, 2 * np.pi)
            t = dataclasses.replace(t, view=(float(np.tan(off) * np.sin(az)), float(np.tan(off) * np.cos(az))))
        o = rng.normal(0, base_jitter_m, 2).clip(-2.5 * base_jitter_m, 2.5 * base_jitter_m)
        h = hub_offset(t) + o
        if np.abs(h).max() < lim:
            break
    img = bg.astype(np.float32)
    white = rng.uniform(185, 252)
    if rng.random() < 0.22:
        img = snow(img, rng)
        white = rng.uniform(150, 250)
    az, el = np.deg2rad(t.sun[0]), np.deg2rad(t.sun[1])
    ks = (-np.sin(az) / np.tan(el), -np.cos(az) / np.tan(el))
    lum = {"tower": white * rng.uniform(0.6, 0.98), "bar": white * rng.uniform(0.45, 0.75), "nacelle": white * rng.uniform(0.5, 1.0),
           "hub": white * rng.uniform(0.75, 1.02), "blade": white * rng.uniform(0.85, 1.03)}
    gear = [(rng.uniform(-0.65, 0.1), rng.uniform(0.02, 0.14), rng.uniform(0.1, 0.5), rng.uniform(30, 200))
            for _ in range(int(rng.integers(0, 4)))]
    roof = (white * rng.uniform(0.9, 1.1), gear)
    sh, pre, al = _layers(t, n, gsd, o, lum, roof, ks)
    dark = rng.uniform(0.35, 0.85) * np.array([0.88, 1.0, 1.06], np.float32)
    img = img * (1 - cv2.GaussianBlur(sh, (0, 0), 0.35 / gsd + 0.2)[..., None] * dark)
    warm = np.array([rng.uniform(0.94, 1.0), 1.0, 1.0], np.float32)

    def comp(pre, al):
        return img * (1 - al[..., None]) + pre[..., None] * warm

    a = b = comp(pre, al)
    if rng.random() < 0.6:
        if rng.random() < 0.7 and t.pitch < 40:  # rotor en marche : 3 à 25° entre bandes
            _, p2, a2 = _layers(dataclasses.replace(t, phase=t.phase + rng.uniform(3, 25)), n, gsd, o, lum, roof)
            b = comp(p2, a2)
        a = pansharpen(a, b, gsd, rng)
    else:
        a = cv2.GaussianBlur(a, (0, 0), rng.uniform(0.3, 0.9))
    return finish(a, rng), t, (n / 2 - 0.5 + h[0] / gsd, n / 2 - 0.5 - h[1] / gsd)


# --- ombre au sol -------------------------------------------------------------

def ground_projection(sun, slope=(0.0, 0.0)):
    """Projection d'un point 3D le long des rayons du soleil sur un sol incliné (dz/dest, dz/dnord).

    Renvoie la matrice 2x3 telle que (est, nord) = M @ (x, y, z). Sol plat : M = [I | -cot(el) s]."""
    a, te = np.deg2rad(sun[0] + 180), np.tan(np.deg2rad(sun[1]))
    d, g = np.array([np.sin(a), np.cos(a)]), np.asarray(slope, float)
    den = te + g @ d
    if den < 0.1:
        raise ValueError("terrain dans l'ombre : soleil sous la pente")
    return np.hstack([np.eye(2) - np.outer(d, g) / den, d[:, None] / den])


def shadow_mask(t, n, gsd, offset, M):
    """Ombre portée (n, n), 0-1, avec la pénombre due au diamètre du soleil (0,53°)."""
    N, g = n * SS, gsd / SS
    m = np.zeros((N, N), np.uint8)
    for kind, P in _parts(t):
        q = P @ M.T + offset
        p = np.round(np.stack([N / 2 + q[:, 0] / g, N / 2 - q[:, 1] / g], 1) * 16).clip(-1e8, 1e8).astype(np.int32)
        if kind == "bar":
            cv2.line(m, tuple(map(int, p[0])), tuple(map(int, p[1])), 255, max(1, round(0.28 / g)), cv2.LINE_AA, 4)
        else:
            cv2.fillConvexPoly(m, cv2.convexHull(p), 255, cv2.LINE_AA, 4)
    m = cv2.resize(m, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    el, az = np.deg2rad(t.sun[1]), np.deg2rad(t.sun[0])
    s = 0.25 * 0.00925 * t.hub_h / np.sin(el) / gsd  # écart-type en travers ; étiré de 1/sin(el) dans l'axe du soleil
    k = 2 * int(np.ceil(3 * s / np.sin(el))) + 1
    if k <= 1:
        return m
    x, y = np.meshgrid(np.arange(k) - k // 2, k // 2 - np.arange(k))
    u, v = x * np.sin(az) + y * np.cos(az), x * np.cos(az) - y * np.sin(az)
    G = np.exp(-0.5 * ((u * np.sin(el) / s) ** 2 + (v / s) ** 2)).astype(np.float32)
    return cv2.filter2D(m, -1, G / G.sum(), borderType=cv2.BORDER_REPLICATE)


def canopy(m, gsd, rng):
    """Ombre tombée sur un couvert (arbres, blocs) : contours brisés. Renvoie (masque, déplacement type en m)."""
    n, amp = m.shape[0], float(rng.uniform(0.3, 6))
    k = max(4, int(n * gsd / rng.uniform(3, 9)))
    f = [cv2.resize(rng.normal(0, 1, (k, k)).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC) * amp / gsd for _ in range(2)]
    x, y = np.meshgrid(np.arange(n, dtype=np.float32), np.arange(n, dtype=np.float32))
    return cv2.remap(m, x + f[0], y + f[1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), amp


def sample_shadow(bg, gsd, rng, visible=True, margin=0.42):
    """Vignette centrée près de l'ombre du moyeu. Renvoie (image, Turbine de l'ombre, (x, y) de l'ombre du moyeu, lisible).

    L'éolienne visible reçoit un azimut **indépendant** de celui de son ombre : un réseau entraîné
    là-dessus ne peut lire que l'ombre, et ses erreurs ne copient pas celles de la lecture directe."""
    n = bg.shape[0]
    while True:
        t = sample_turbine(rng)
        t = dataclasses.replace(t, sun=(t.sun[0], float(rng.uniform(20, 76))))
        slope = rng.normal(0, 0.05, 2).clip(-0.2, 0.2) if rng.random() < 0.7 else np.zeros(2)
        try:
            M = ground_projection(t.sun, slope)
        except ValueError:
            continue
        a, s = np.deg2rad(t.yaw), t.radius / 45.0
        L = t.nacelle[0]
        f = 0.25 * L + 1.6 * s
        h = M @ np.array([np.sin(a) * f, np.cos(a) * f, t.hub_h])
        d = M[:, 2] / np.hypot(*M[:, 2])
        # erreur de centrage : surtout le long de l'ombre (hauteur de moyeu mal connue, pente)
        o = d * rng.normal(0, 0.12) * np.hypot(*h) + rng.normal(0, 5, 2)
        if np.abs(o).max() < margin * n * gsd:
            break
    base = o - h  # pied du mât dans le repère de la vignette
    img, white, ok = bg.astype(np.float32), rng.uniform(185, 252), visible
    if rng.random() < 0.25:
        img, white = snow(img, rng), rng.uniform(150, 250)
    if visible:
        sh = shadow_mask(t, n, gsd, base, M)
        if rng.random() < 0.22:
            sh, amp = canopy(sh, gsd, rng)
            ok = amp < 2.5
        dark = rng.uniform(0.3, 0.88) * np.array([0.86, 1.0, 1.06], np.float32)
        img = img * (1 - np.clip(sh[..., None] * dark, 0, 0.97))
    q = dataclasses.replace(t, yaw=float(rng.uniform(0, 360)), phase=float(rng.uniform(0, 120)))
    if rng.random() < 0.8:
        off, az = np.deg2rad(rng.uniform(0, 38)), rng.uniform(0, 2 * np.pi)
        q = dataclasses.replace(q, view=(float(np.tan(off) * np.sin(az)), float(np.tan(off) * np.cos(az))))
    lum = {"tower": white * rng.uniform(0.6, 0.98), "bar": white * rng.uniform(0.45, 0.75), "nacelle": white * rng.uniform(0.5, 1.0),
           "hub": white * rng.uniform(0.75, 1.02), "blade": white * rng.uniform(0.85, 1.03)}
    _, pre, al = _layers(q, n, gsd, base, lum, (white * rng.uniform(0.9, 1.1), []))
    img = img * (1 - al[..., None]) + pre[..., None]
    img = pansharpen(img, img, gsd, rng) if rng.random() < 0.6 else cv2.GaussianBlur(img, (0, 0), rng.uniform(0.3, 0.9))
    return finish(img, rng), t, (n / 2 - 0.5 + o[0] / gsd, n / 2 - 0.5 - o[1] / gsd), ok
