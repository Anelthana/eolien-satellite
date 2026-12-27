"""Ce que l'image ajoute à la météo. Même vérité (le laser), mêmes machines : la direction lue par l'outil, contre celle du vent d'ERA5 à la même heure.

    python scripts/66_weather_alone.py vent     # vent d'ERA5 à 100 m, à l'heure de chaque photo -> results/meteo_seule.csv
    python scripts/66_weather_alone.py bilan    # sans réseau -> results/meteo_seule_bilan.json

  Couples photo et laser à 10 minutes au plus : les ensembles principaux de l'Estonie et du cinquième essai (docs/protocole_laser.md), lus par les réseaux livrés, avec l'heure.
"""
import argparse
import concurrent.futures as cf
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

RESULTS = Path(__file__).resolve().parents[1] / "results"
WIND, REPORT = RESULTS / "meteo_seule.csv", RESULTS / "meteo_seule_bilan.json"


def pairs():
    """Ensembles principaux : une ligne par couple photo et laser."""
    a = pd.concat([pd.read_csv(RESULTS / f"{n}.csv") for n in ("laser_points", "laser_japon")])
    a = a[(a.minutes <= 10) & (a.jours_proches == 1) & (a.etalement <= 10)].assign(essai="cinquième essai", statut=lambda t: t.statut_complet, lu=lambda t: t.lu_complet)
    b = pd.read_csv(RESULTS / "libre_laser_estonie.csv")
    b = b[(b.minutes <= 10) & b.jour_unique & (b.etalement <= 10)].assign(essai="Estonie", statut=lambda t: t.statut_v150_complet, lu=lambda t: t.lu_v150_complet)
    return pd.concat([a, b])[["essai", "id", "lon", "lat", "jour", "photo_utc", "laser", "statut", "lu"]].reset_index(drop=True)


def vent():
    """Vent entre les quatre points de grille et les deux heures qui entourent chaque photo."""
    from eolien.era5 import open_store
    g, d = open_store(), pairs()
    t = (pd.to_datetime(d.jour) + pd.to_timedelta(d.photo_utc, unit="h") - pd.Timestamp("1900-01-01")) / pd.Timedelta("1h")
    h, part = np.floor(t).astype(int), t % 1

    def field(k):
        return k, np.stack([g[f"100m_{c}_component_of_wind"][k] for c in "uv"])
    y, x = (90 - d.lat.to_numpy()) / 0.25, (d.lon.to_numpy() % 360) / 0.25
    i, j, fy, fx = y.astype(int), x.astype(int), y % 1, x % 1
    uv = np.zeros((len(d), 2))
    with cf.ThreadPoolExecutor(6) as ex:
        for k, f in ex.map(field, sorted({*h, *(h + 1)})):
            for near, weight in ((h == k, 1 - part), (h + 1 == k, part)):
                q = np.flatnonzero(near)
                for dy, dx in ((0, 0), (0, 1), (1, 0), (1, 1)):
                    w = weight.to_numpy()[q] * np.abs(1 - dy - fy[q]) * np.abs(1 - dx - fx[q])
                    uv[q] += (w * f[:, i[q] + dy, (j[q] + dx) % 1440]).T
    d["vent"], d["vent_de"] = np.hypot(*uv.T).round(1), (np.degrees(np.arctan2(*-uv.T)) % 360).round(1)
    d[["essai", "id", "vent", "vent_de"]].to_csv(WIND, index=False)


def compare(d):
    """Écart au laser de l'outil et de la météo, sur les mêmes lectures acceptées."""
    d = d[d.statut == "ok"]
    out = dict(lectures=len(d), jours=d.jour.nunique())
    for name, e in (("outil", np.abs(diff(d.lu, d.laser))), ("meteo", np.abs(diff(d.vent_de, d.laser)))):
        out[name] = dict(mediane=round(float(e.median()), 1), p90=round(float(e.quantile(0.9)), 1), a_moins_de_10=round(float((e <= 10).mean()), 2), plus_de_30=int((e > 30).sum()))
    return out


def bilan():
    d = pairs().merge(pd.read_csv(WIND), on=["essai", "id"])
    return {name: dict(tous=compare(g), vent_de_4_ms_ou_plus=compare(g[g.vent >= 4]), vent_faible=compare(g[g.vent < 4])) for name, g in (("ensemble", d), *d.groupby("essai"))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["vent", "bilan"])
    if ap.parse_args().etape == "vent":
        vent()
    else:
        text = json.dumps(bilan(), indent=1, ensure_ascii=False)
        REPORT.write_text(text + "\n")
        print(text)
