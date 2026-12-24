"""Date d'une scène SPOT 6/7 non datée, par le cycle orbital (26 jours, 379 orbites).

Le mât penche à l'opposé du satellite : son inclinaison donne la distance entre la trace au sol et
le site. Les scènes datées fixent la phase de chaque satellite ; on cherche ensuite les jours où la
trace passe là où l'image l'exige. N'utilise ni les mesures de nacelle ni les azimuts lus.
"""
import json
import math
from datetime import date, timedelta

import numpy as np

H, HUB, REV, CYCLE = 694.0, 80.0, 379, 26
INC, HB, SM = math.radians(98.2), (5.587, 48.453), (2.801, 49.841)
# satellite, date, site, déplacement du moyeu (est, nord) en m, relevé sur trois mâts (sept pour 2020)
SCENES = [(6, date(2014, 7, 2), HB, (12.9, 10.7)), (6, date(2015, 8, 22), HB, (6.0, -8.9)),
          (6, date(2016, 3, 17), HB, (3.5, -24.9)), (6, date(2017, 6, 21), HB, (14.4, -13.7)),
          (6, date(2014, 6, 23), SM, (18.5, -13.7)), (6, date(2015, 9, 10), SM, (-12.8, 12.4)),
          (7, date(2016, 8, 24), SM, (22.7, 4.6)), (6, date(2017, 5, 26), SM, (-17.1, -17.9))]
TARGET = (SM, (0.8, -14.6))
REF, STEP = date(2014, 1, 1), 360 * CYCLE / REV


def lon_at(lat):
    """Écart de longitude entre l'équateur et ``lat`` sur la trace descendante (Terre tournante)."""
    u = math.pi - math.asin(math.sin(math.radians(lat)) / math.sin(INC))
    return math.degrees(math.atan2(math.cos(INC) * math.sin(u), math.cos(u))) - math.degrees(u) * CYCLE / REV


def crossing(site, lean):
    """Longitude d'équateur de la trace qui explique l'inclinaison observée."""
    lon, lat = site
    e = 0.01
    dx, dy = (lon_at(lat - e) - lon_at(lat + e)) * math.cos(math.radians(lat)), -2 * e
    ux, uy = dx / math.hypot(dx, dy), dy / math.hypot(dx, dy)  # sens de vol
    cross = (lean[0] * -uy + lean[1] * ux) / HUB * H  # km, positif : trace à l'ouest du site
    return lon - cross / abs(uy) / (111.32 * math.cos(math.radians(lat))) - lon_at(lat)


def shift(d):
    return -STEP * round((d - REF).days * REV / CYCLE)


def wrap(x):
    return (np.asarray(x) + 180) % 360 - 180


km = 111.32 * math.cos(math.radians(TARGET[0][1]))
phase = {}
for sat in (6, 7):
    S = [(d, float(wrap(crossing(s, m) - shift(d)))) for k, d, s, m in SCENES if k == sat]
    # la phase n'est définie qu'à un tour d'orbite près sur la grille des traces
    ref = S[0][1]
    v = np.array([ref + float(wrap(x - ref)) for _, x in S])
    phase[sat] = float(np.median(v))
    print(f"SPOT {sat} : phase {phase[sat]:.2f}°, écarts des scènes datées (km) :", {str(d): round((x - phase[sat]) * km) for (d, _), x in zip(S, v)})
print("SPOT 7 - SPOT 6 en rang d'orbite :", round(float(wrap(phase[7] - phase[6])) / (360 / REV), 2), "traces de", round(360 / REV * km), "km")
need, R = crossing(*TARGET), []
for sat in (6, 7):
    for n in range(20):
        d = date(2020, 4, 18) + timedelta(days=n)
        R.append((abs(g := float(wrap(phase[sat] + shift(d) - need)) * km), str(d), sat, round(g)))
R.sort()
print("trace requise : écart (km) des meilleurs jours, 18 avril - 7 mai 2020")
for _, d, sat, g in R[:8]:
    print("  ", d, f"SPOT {sat}", g)
# Heure de passage : à latitude donnée, l'heure solaire locale sous la trace est constante (orbite héliosynchrone).
UTC = {date(2014, 7, 2): "10:18:17", date(2015, 8, 22): "10:16:13", date(2016, 3, 17): "10:17:41", date(2017, 6, 21): "10:20:08",
       date(2014, 6, 23): "10:36:27", date(2015, 9, 10): "10:20:15", date(2016, 8, 24): "10:36:51", date(2017, 5, 26): "10:19:19"}
T = []
for sat, d, s, m in SCENES:
    h, mi, se = map(int, UTC[d].split(":"))
    T.append(60 * h + mi + se / 60 + 4 * (crossing(s, m) + lon_at(s[1])))
t0 = 4 * (need + lon_at(TARGET[0][1]))
est = np.array(T) - t0
fmt = lambda x: f"{int(x // 60)}:{int(x % 60):02d}"
print("heure de passage prédite par chaque scène datée :", [f"{d} SPOT{k} {fmt(x)}" for (k, d, _, _), x in zip(SCENES, est)])
print("médiane", fmt(np.median(est)), "; étendue", fmt(est.min()), "-", fmt(est.max()))
json.dump([dict(jour=d, satellite=s, ecart_km=g) for _, d, s, g in R], open("results/scada_smarteole_date.json", "w"), indent=1)
