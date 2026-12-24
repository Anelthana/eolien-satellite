"""Simulateur géométrique d'éoliennes vues du ciel, avec azimut connu.

Conventions
-----------
* Repère sol : x = est, y = nord, z = altitude, en mètres, origine au pied du mât.
* ``yaw`` : azimut vers lequel le rotor fait face, en degrés, sens horaire depuis
  le nord. Pour une machine face au vent c'est la direction *d'où vient* le vent,
  donc la convention météo, directement comparable à ERA5.
* Image : nord en haut. Un point (x, y, z) se projette en (x + z*kx, y + z*ky),
  avec k = tan(angle hors nadir) dans la direction de dévers. Un vecteur horizontal
  garde donc son azimut : la nacelle se lit directement comme un angle dans l'image.
* L'ombre au sol est la même projection, avec k = -cot(élévation solaire).

Chaque pièce est l'enveloppe convexe de points 3D projetés, ce qui sert à la
fois pour l'objet et pour son ombre.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

SS = 3  # suréchantillonnage du rendu, pour l'anticrénelage


@dataclass
class Turbine:
    yaw: float
    hub_h: float = 80.0
    radius: float = 45.0
    phase: float = 0.0  # position des pales dans le plan du rotor, degrés
    pitch: float = 5.0  # calage des pales ; ~85 = en drapeau
    n_blades: int = 3
    tilt: float = 5.0
    lattice: bool = False
    view: tuple[float, float] = (0.0, 0.0)  # (kx, ky)
    sun: tuple[float, float] = (0.0, 45.0)  # (azimut, élévation) en degrés
    nacelle: tuple[float, float, float] = field(default=(0.0, 0.0, 0.0))  # L, l, h
    style: str = "box"  # box (Vestas...), taper (Siemens : effilée), egg (Enercon : ovoïde)
    spinner: float = 1.4  # longueur du cône devant les pales, m pour R = 45 m


def _parts(t: Turbine):
    """Pièces de la machine : liste de (type, nuages de points 3D convexes)."""
    a = np.deg2rad(t.yaw)
    fwd = np.array([np.sin(a), np.cos(a), 0.0])  # vers le vent
    side = np.array([np.cos(a), -np.sin(a), 0.0])
    up = np.array([0.0, 0.0, 1.0])
    s = t.radius / 45.0
    L, W, H = t.nacelle if t.nacelle[0] > 0 else (11.0 * s, 3.6 * s, 3.8 * s)
    top = np.array([0.0, 0.0, t.hub_h])
    out = []

    rb, rt = 2.1 * s ** 0.8, 1.3 * s ** 0.8
    ang = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    ring = np.stack([np.cos(ang), np.sin(ang), 0 * ang], 1)
    if t.lattice:
        rb, rt = 3.6 * s, 1.2 * s
        legs = np.array([[1, 1, 0], [1, -1, 0], [-1, -1, 0], [-1, 1, 0]], float)
        lv = np.linspace(0, 1, 7)
        P = [legs * (rb + (rt - rb) * u) + up * t.hub_h * u for u in lv]
        for i in range(4):
            out.append(("bar", np.stack([P[0][i], P[-1][i]])))
            for j in range(6):
                out.append(("bar", np.stack([P[j][i], P[j + 1][(i + 1) % 4]])))
    else:
        out.append(("tower", np.concatenate([ring * rb, ring * rt + up * (t.hub_h - H / 2)])))

    # Nacelle : l'essentiel du volume est derrière le mât (côté sous le vent).
    f, b = 0.25 * L, -0.75 * L

    def rings(profile):  # solide de révolution aplati : (abscisse, demi-largeur relative)
        return np.concatenate([top + fwd * u + np.outer(np.cos(ang), side) * r * W / 2 + np.outer(np.sin(ang), up) * r * H / 2
                               for u, r in profile])

    if t.style == "egg":
        out.append(("nacelle", rings([(f, 0.85), (0.1 * L, 1.0), (-0.15 * L, 0.98), (-0.4 * L, 0.78), (-0.62 * L, 0.45), (b, 0.1)])))
    elif t.style == "taper":
        out.append(("nacelle", rings([(f, 0.95), (-0.2 * L, 1.0), (b, 0.72)])))
        out.append(("nacelle", rings([(b, 0.3), (b - 0.09 * L, 0.12)])))  # mât météo à l'arrière
    else:
        box = [top + fwd * u + side * v * W / 2 + up * w * H / 2 for u in (f, b) for v in (-1, 1) for w in (-1, 1)]
        out.append(("nacelle", np.array(box)))

    til = np.deg2rad(t.tilt)
    axis = fwd * np.cos(til) + up * np.sin(til)
    e_up = np.cross(side, axis)
    e_up *= np.sign(e_up[2])
    hub = top + fwd * (f + 1.6 * s)
    rh = {"box": 1.4 * s, "taper": 0.45 * W, "egg": 0.42 * W}[t.style]
    tip = hub + axis * t.spinner * s
    out.append(("hub", np.concatenate([top + fwd * f + (side * np.cos(q) + up * np.sin(q))[None] * rh for q in ang[::2]]
                                      + [tip + (side * np.cos(q) + up * np.sin(q))[None] * 0.3 * rh for q in ang[::4]])))

    r = np.array([0.02, 0.07, 0.2, 0.45, 0.75, 0.96, 1.0]) * t.radius
    chord = np.array([2.0, 2.2, 3.4, 2.4, 1.5, 0.8, 0.2]) * s ** 0.9
    thick = np.array([2.0, 1.9, 0.9, 0.5, 0.3, 0.15, 0.05]) * s ** 0.9
    twist = np.array([14, 14, 11, 6, 2, 0, 0.0])
    q = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    for k in range(t.n_blades):
        p = np.deg2rad(t.phase + 360.0 * k / t.n_blades)
        rad = e_up * np.cos(p) + side * np.sin(p)
        tan = -e_up * np.sin(p) + side * np.cos(p)
        sec = []
        for ri, c, h, tw in zip(r, chord, thick, twist, strict=True):
            g = np.deg2rad(t.pitch + tw)
            u, v = tan * np.cos(g) + axis * np.sin(g), -tan * np.sin(g) + axis * np.cos(g)
            sec.append(hub + rad * ri + np.outer(np.cos(q), u) * c / 2 + np.outer(np.sin(q), v) * h / 2)
        out += [("blade", np.concatenate([sec[i], sec[i + 1]])) for i in range(len(sec) - 1)]
    return out


def render(t: Turbine, bg: np.ndarray, gsd: float, offset=(0.0, 0.0), rng: np.random.Generator | None = None,
           shadow: float = 0.65, white: float = 225.0):
    """Incruste l'éolienne dans ``bg`` (BGR uint8, carré, ``gsd`` m/px)."""
    rng = rng or np.random.default_rng(0)
    n = bg.shape[0]
    N, g = n * SS, gsd / SS

    def px(P, kx, ky):
        X = P[:, 0] + P[:, 2] * kx + offset[0]
        Y = P[:, 1] + P[:, 2] * ky + offset[1]
        # 4 bits de précision sous-pixel pour cv2
        return np.round(np.stack([N / 2 + X / g, N / 2 - Y / g], 1) * 16).astype(np.int32)

    def draw(mask, kind, P, k, val):
        p = px(P, *k)
        if kind == "bar":
            cv2.line(mask, tuple(map(int, p[0])), tuple(map(int, p[1])), val, max(1, int(round(0.28 / g))), cv2.LINE_AA, 4)
        else:
            cv2.fillConvexPoly(mask, cv2.convexHull(p), val, cv2.LINE_AA, 4)

    parts = _parts(t)
    az, el = np.deg2rad(t.sun[0]), np.deg2rad(t.sun[1])
    ks = (-np.sin(az) / np.tan(el), -np.cos(az) / np.tan(el))
    m = np.zeros((N, N), np.uint8)
    for kind, P in parts:
        draw(m, kind, P, ks, 255)
    sh = cv2.resize(m, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    sh = cv2.GaussianBlur(sh, (0, 0), 0.35 / gsd + 0.2)[..., None]
    tint = np.array([0.88, 1.0, 1.06], np.float32)  # l'ombre tire vers le bleu
    img = bg.astype(np.float32) * (1 - sh * shadow * tint)

    # Éclairage : une face plus sombre si elle tourne le dos au soleil.
    a = np.deg2rad(t.yaw)
    facing = float(np.cos(az - a))
    lum = {"tower": white * rng.uniform(0.72, 0.97), "bar": white * rng.uniform(0.45, 0.75),
           "nacelle": white * rng.uniform(0.9, 1.08), "hub": white * (0.9 + 0.08 * facing), "blade": white}
    parts.sort(key=lambda q: q[1][:, 2].mean() + (5 if q[0] == "nacelle" else 0))
    col, alpha = np.zeros((N, N), np.uint8), np.zeros((N, N), np.uint8)
    for kind, P in parts:
        v = lum[kind] * (rng.uniform(0.88, 1.06) if kind == "blade" else 1.0)
        draw(col, kind, P, t.view, int(np.clip(v, 0, 255)))
        draw(alpha, kind, P, t.view, 255)
        if kind == "nacelle" and t.style == "box" and rng.random() < 0.6:  # équipements sombres en toiture
            c, d = P.mean(0) + [0, 0, np.ptp(P[:, 2]) / 2], (P[0] - P[4])
            q0 = c + d * rng.uniform(-0.4, 0.3)
            w = (P[2] - P[0]) * rng.uniform(0.15, 0.4)
            e = d * rng.uniform(0.05, 0.14)
            draw(col, "nacelle", np.stack([q0 + w + e, q0 - w + e, q0 - w - e, q0 + w - e]), t.view, int(rng.uniform(40, 170)))
    al = cv2.resize(alpha, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255
    pre = cv2.resize(cv2.multiply(col, alpha, scale=1 / 255.0), (n, n), interpolation=cv2.INTER_AREA).astype(np.float32)
    return np.clip(img * (1 - al) + pre[..., None] * np.array([1.0, 1.0, 0.985], np.float32), 0, 255)


def sample_turbine(rng: np.random.Generator) -> Turbine:
    """Tire une machine et une géométrie de prise de vue plausibles."""
    R = float(np.clip(rng.lognormal(np.log(40), 0.35), 14, 80))
    hub = float(R * rng.uniform(1.25, 2.1) + 6)
    s = R / 45.0
    style = str(rng.choice(["box", "taper", "egg"], p=[0.45, 0.33, 0.22]))
    nac = {"box": lambda: (rng.uniform(8.5, 14), rng.uniform(2.8, 4.4), rng.uniform(3, 4.4)),
           "taper": lambda: (rng.uniform(10, 16), rng.uniform(2.8, 4.2), rng.uniform(3, 4.4)),
           "egg": lambda: (rng.uniform(7, 12), rng.uniform(4, 6.5), rng.uniform(4, 6.5))}[style]()
    spin = {"box": (1.0, 2.6), "taper": (2.5, 5.0), "egg": (1.0, 2.6)}[style]
    off, vaz = np.deg2rad(abs(rng.normal(0, 14))), rng.uniform(0, 2 * np.pi)
    off = min(off, np.deg2rad(35))
    return Turbine(
        yaw=float(rng.uniform(0, 360)), hub_h=hub, radius=R, phase=float(rng.uniform(0, 360)),
        pitch=float(rng.uniform(-2, 25) if rng.random() < 0.8 else rng.uniform(60, 92)),
        n_blades=2 if rng.random() < 0.08 else 3, tilt=float(rng.uniform(2, 7)),
        lattice=bool(R < 32 and style != "egg" and rng.random() < 0.5),
        view=(float(np.tan(off) * np.sin(vaz)), float(np.tan(off) * np.cos(vaz))),
        sun=(float(rng.uniform(0, 360)), float(rng.uniform(18, 75))),
        nacelle=tuple(float(v * s) for v in nac), style=style, spinner=float(rng.uniform(*spin)),
    )


def degrade(img: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """PSF, contraste, bruit et JPEG : ce qui sépare un rendu d'une vraie image."""
    img = cv2.GaussianBlur(img, (0, 0), rng.uniform(0.3, 0.9))
    if rng.random() < 0.3:  # accentuation, fréquente sur les produits diffusés
        img = img + rng.uniform(0.3, 1.0) * (img - cv2.GaussianBlur(img, (0, 0), 1.0))
    gain = rng.uniform(0.7, 1.25) * rng.uniform(0.95, 1.05, 3)
    img = 255 * np.clip(np.clip(img, 0, 255) / 255 * gain, 0, 1) ** rng.uniform(0.8, 1.25)
    img = img + rng.normal(0, rng.uniform(0.5, 5), img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    if rng.random() < 0.5:
        img = cv2.imdecode(cv2.imencode(".jpg", img, [1, int(rng.integers(55, 95))])[1], 1)
    return img


def sample(bg: np.ndarray, gsd: float, rng: np.random.Generator, jitter_m: float = 8.0):
    """Vignette synthétique complète. Renvoie (image uint8 BGR, Turbine)."""
    lim = 0.43 * bg.shape[0] * gsd  # le moyeu doit rester dans le cadre
    while True:
        t = sample_turbine(rng)
        off = rng.normal(0, jitter_m / 2, 2).clip(-jitter_m, jitter_m)
        if np.abs(off + np.array(t.view) * t.hub_h).max() < lim:
            break
    img = render(t, bg, gsd, tuple(off), rng, shadow=float(rng.uniform(0.35, 0.8)), white=float(rng.uniform(185, 250)))
    return degrade(img, rng), t
