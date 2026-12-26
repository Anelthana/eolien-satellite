"""Second avis : l'azimut lu dans l'ombre au sol, redressée comme si l'on regardait depuis le soleil."""
from __future__ import annotations

import math

from .engine import decode_yaw
from .fusion import rotate
from .sun import SunView

SIZE, GSD, HEIGHT = 224, 0.8, 95.0  # vue des réseaux : pixels, mètres par pixel, hauteur de moyeu courante
SUN_RANGE = (15, 75)  # soleil trop bas : ombre démesurée ; trop haut : cachée sous la machine
LOOKS = (1.0, 0.53, 1.5)  # hauteurs visées, rapportées à celle attendue : petites machines, positions décalées, très grands mâts


def scale(height, zoom=1.0):
    """Mètres par pixel de la vue. Au-delà de 95 m elle recule, pour qu'un grand rotor y tienne en entier ; en gros plan (``zoom`` > 1), elle
    s'approche d'autant que la machine est petite."""
    return GSD * max(1.0 / zoom, height / HEIGHT) if zoom > 1 else GSD * max(1.0, height / HEIGHT)


def view(gsd, foot, az, el, height, zoom=1.0):
    """Vue centrée à ``height`` m au-dessus du pied."""
    return SunView(gsd, foot, az, el, height, SIZE, scale(height, zoom))


def reach(el, height, zoom=1.0):
    """Demi-côté, en mètres, de la vignette au sol qui couvre la vue, centrée sur l'ombre d'un point à ``height`` m."""
    return math.hypot(1 / math.tan(math.radians(el)), 1) * SIZE * scale(height, zoom) / 2 + 3


def plausible(across, height, expected, slack=25.0):
    """L'ombre trouvée peut-elle être celle du moyeu ? Le pied du mât est au sol : l'écart en travers des rayons ne vient que de
    la position fournie, à ``slack`` mètres près. Dans l'axe, il s'ajoute une hauteur mal connue et la pente."""
    return abs(across) <= slack and 0.2 <= height / expected <= 2.0


def read(engine, make, expected, min_presence=0.5, insist=None, slack=25.0):
    """Cherche l'ombre de chaque machine à la hauteur attendue, puis plus bas et plus haut si elle n'y est pas.

    ``make(i, h)`` : (vue, image redressée) de la machine ``i`` centrée à ``h`` m, ou None ; ``expected`` : {machine: hauteur} ;
    ``insist`` : machines pour lesquelles les autres hauteurs valent la peine (toutes par défaut).
    Renvoie ({machine: présence}, {machine: dict(across, height, probs, yaw, conf)}), azimuts dans le repère de l'image."""
    presence, found = {}, {}
    for k in LOOKS:
        left = [i for i in expected if i not in found and (k == 1 or insist is None or i in insist)]
        got = [(i, *v) for i in left if (v := make(i, expected[i] * k)) is not None]
        if not got:
            continue
        q = engine.predict([im for _, _, im in got], GSD, kind="shadow_")
        P = rotate(q["probs"], [v.az + 180 for _, v, _ in got])
        yaw, conf = decode_yaw(P)
        for j, (i, v, _) in enumerate(got):
            p, (across, height) = float(q["presence"][j]), v.metres(q["hub"][j])
            presence[i] = max(p, presence.get(i, 0.0))
            if p >= min_presence and plausible(across, height, expected[i], slack):
                presence[i] = p
                found[i] = dict(across=float(across), height=float(height), probs=P[j], yaw=float(yaw[j]), conf=float(conf[j]))
    return presence, found
