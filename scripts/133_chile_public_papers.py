"""L'éolienne du Chili face aux documents publics du parc : son numéro officiel, et le vent qui tourne à l'heure du satellite.

Contrôles faits APRÈS avoir vu les résultats de l'essai 56 : ils aident à comprendre, ils ne comptent pas comme preuve.

numeros : relie nos 17 machines aux coordonnées officielles du parc (data/chili_numeros.csv).
heures  : télécharge le vent d'ERA5 deux heures avant, pendant et une heure après chaque passage (open-meteo.com).
juger   : l'écart de la machine selon que le vent est stable ou tourne. Sans réseau.

Exemple : python scripts/133_chile_public_papers.py juger
"""

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
NUMBERS, HOURS, REPORT = ROOT / "data" / "chili_numeros.csv", ROOT / "results" / "chili_vent_heures.csv", ROOT / "results" / "chili_documents_bilan.json"
MACHINE, STEADY = 9, 20.0  # degrés de rotation du vent en dessous desquels on le dit stable, de chaque côté du passage
PLACE = "latitude=-22.8848&longitude=-68.961"

_spec = importlib.util.spec_from_file_location("essai56", ROOT / "scripts" / "131_chile_unread_years.py")
chile = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chile)


def utm19(lon, lat):
    """Longitude et latitude WGS84 vers UTM 19 sud, en mètres : la grille des documents chiliens."""
    a, f, k = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f)
    ep, p = e2 / (1 - e2), np.radians(lat)
    n, t, c = a / np.sqrt(1 - e2 * np.sin(p) ** 2), np.tan(p) ** 2, ep * np.cos(p) ** 2
    q = np.cos(p) * np.radians(lon + 69)
    m = a * ((1 - e2 / 4 - 3 * e2**2 / 64) * p - (3 * e2 / 8 + 3 * e2**2 / 32) * np.sin(2 * p) + 15 * e2**2 / 256 * np.sin(4 * p))
    return 5e5 + k * n * (q + (1 - t + c) * q**3 / 6), 1e7 + k * (m + n * np.tan(p) * (q**2 / 2 + (5 - t + 9 * c) * q**4 / 24))


def numbers():
    """Numéro officiel de chaque machine lue, distance à sa coordonnée officielle et à la suivante, en mètres."""
    known, out = pd.read_csv(NUMBERS), {}
    for r in chile.everything().drop_duplicates("m").sort_values("m").itertuples():
        x, y = utm19(r.lon, r.lat)
        far = np.hypot(known.est_m - x, known.nord_m - y)
        i, j = far.nsmallest(2).index
        out[str(int(r.m))] = dict(numero=known.numero[i], a_metres=round(float(far[i]), 1), suivante_a_metres=round(float(far[j])))
    return out


def fetch():
    import urllib.request

    t = pd.to_datetime(sorted(chile.gaps(chile.everything(), MACHINE)[0].t))
    url = f"https://archive-api.open-meteo.com/v1/archive?{PLACE}&start_date={t.min():%Y-%m-%d}&end_date={t.max():%Y-%m-%d}&hourly=wind_speed_100m,wind_direction_100m&wind_speed_unit=ms&timezone=GMT"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien-research/1.0"}), timeout=60) as r:
        h = pd.DataFrame(json.load(r)["hourly"])
    h = h.set_index(pd.to_datetime(h.time))
    at = t.round("h")
    d = {f"deg_{name}": h.wind_direction_100m.reindex(at + pd.Timedelta(hours=k)).to_numpy() for name, k in (("avant_2h", -2), ("passage", 0), ("apres_1h", 1))}
    pd.DataFrame(dict(t=t.strftime("%Y-%m-%dT%H:%M:%S"), **d, ms_passage=h.wind_speed_100m.reindex(at).to_numpy())).to_csv(HOURS, index=False)


def judge():
    e = chile.gaps(chile.everything(), MACHINE)[0]
    e = e.assign(t=pd.to_datetime(e.t)).merge(pd.read_csv(HOURS, parse_dates=["t"]), on="t", how="inner")
    before, after = chile.diff(e.deg_passage, e.deg_avant_2h), chile.diff(e.deg_apres_1h, e.deg_passage)
    steady, turn = (before.abs() < STEADY) & (after.abs() < STEADY), before + after
    out = dict(machine=MACHINE, numeros=numbers(), dates=len(e), vent_stable=chile.summary(e[steady]), vent_qui_tourne=chile.summary(e[~steady]),
               tourne_a_droite=chile.summary(e[~steady & (turn > 0)]), tourne_a_gauche=chile.summary(e[~steady & (turn < 0)]))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("numeros", "heures", "juger"))
    what = p.parse_args().quoi
    if what == "numeros":
        print(json.dumps(numbers(), ensure_ascii=False, indent=1))
    elif what == "heures":
        fetch()
    else:
        judge()


if __name__ == "__main__":
    main()
