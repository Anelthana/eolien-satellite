"""Deux images Pléiades à 0,5 m de La Haute Borne (2013, 2014) face aux capteurs des nacelles (règle : docs/protocole_solutions.md, essai 11).

Dans l'ordre, chaque étape étant publiée avant la suivante :
  lire    images de l'IGN, lues par l'outil livré avec la position du soleil mesurée sur l'ombre des mâts (date inconnue)
  prises  jour et heure : catalogue public DINAMIS, prise dont l'angle de visée place le haut du mât là où l'image le montre
  nord    nord des nacelles par les sillages (scripts/33), sur des périodes de calage stables
  juger   lectures contre nacelles

--scada : table faite par scripts/33_north_by_wakes.py --build. --era5 : era5_wind_la_haute_borne.csv (OpenOA), pour comparer à la météo.
"""
import argparse
import importlib.util
import io
import json
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = "results/pleiades_haute_borne_"
POS = dict(R80711=(5.58484, 48.45693), R80790=(5.58752, 48.45359), R80721=(5.58689, 48.44973), R80736=(5.59246, 48.44603))
SUN = {"PLEIADES.2013": (153.1, 63.3), "PLEIADES.2014": (157.3, 63.4)}  # azimut et hauteur, mesurés sur l'ombre des mâts
WINDOWS = {"PLEIADES.2013": ("2013-04-22", "2014-04-20"), "PLEIADES.2014": ("2014-06-09", "2014-10-31")}
BEFORE = ("avant l'arrêt", "R80790", "2013-01-01", "2013-03-31")  # R80790 ne tourne pas d'avril à décembre 2013
HUB, OVER = 80.0, 4.0  # hauteur du moyeu ; distance du moyeu à l'axe du mât
CATALOGUE = "https://catalogue-dinamis.data-terra.org/arlas-dinamis/arlas/explore/dinamis/_search"


def cd(x, y):
    return (np.asarray(x, float) - np.asarray(y, float) + 180) % 360 - 180


def lire(work):
    import rasterio
    from PIL import Image
    from pyproj import Transformer
    from rasterio.transform import from_origin

    from eolien.cli import main
    x, y = Transformer.from_crs(4326, 2154, always_xy=True).transform(*np.array(list(POS.values())).T)
    x0, y1, gsd = np.floor(min(x) - 300), np.ceil(max(y) + 300), 0.5
    w, h = np.ceil(max(x) + 300 - x0), np.ceil(y1 - (min(y) - 300))
    work.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([dict(id=k, lon=v[0], lat=v[1]) for k, v in POS.items()]).to_csv(work / "positions.csv", index=False)
    R = []
    for image, (az, el) in SUN.items():
        q = dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS=f"ORTHOIMAGERY.ORTHO-SAT.{image}", STYLES="", CRS="EPSG:2154", BBOX=f"{x0},{y1 - h},{x0 + w},{y1}",
                 WIDTH=round(w / gsd), HEIGHT=round(h / gsd), FORMAT="image/png")
        with urllib.request.urlopen(urllib.request.Request("https://data.geopf.fr/wms-r/wms?" + urllib.parse.urlencode(q), headers={"User-Agent": "eolien-research/1.0"}), timeout=120) as r:
            im = np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB"))
        with rasterio.open(work / f"{image}.tif", "w", driver="GTiff", width=im.shape[1], height=im.shape[0], count=3, dtype="uint8", crs="EPSG:2154", transform=from_origin(x0, y1, gsd, gsd)) as f:
            f.write(im.transpose(2, 0, 1))
        main(["run", str(work / f"{image}.tif"), "--positions", str(work / "positions.csv"), "--out", str(work / image), "--sun-azimuth", str(az), "--sun-elevation", str(el),
              "--threads", "1", "--no-metadata", "--overwrite"])
        R += [dict(image=image, turbine=r.id, soleil_azimut=az, soleil_hauteur=el, statut=r.status, azimut_lu=r.yaw_deg, demi_intervalle_90=r.half_width_90_deg, confiance=r.confidence, est=r.hub_east_m, nord=r.hub_north_m, raisons=r.reasons)
              for r in pd.read_csv(work / image / f"{image}.csv").itertuples()]
    pd.DataFrame(R).round(dict(azimut_lu=1, confiance=3, est=1, nord=1)).to_csv(OUT + "lectures.csv", index=False)


def prises():
    ms = [int(pd.Timestamp(d, tz="UTC").timestamp() * 1000) for d in ("2012-01-01", "2018-12-31")]
    q = [("f", "_geometry_wkt:intersects:POINT(5.5880 48.4497)"), ("f", f"metadata.ObservationContext.phenomenonTime.begin:range:[{ms[0]}<{ms[1]}]"),
         ("size", 200), ("sort", "metadata.ObservationContext.phenomenonTime.begin")]
    with urllib.request.urlopen(urllib.request.Request(CATALOGUE + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "eolien-research/1.0"}), timeout=60) as r:
        hits = json.load(r)["hits"]
    R = []
    for h in hits:
        m = h.get("data", h)["metadata"]
        o, n = m["ObservationContext"], m["core"]["identity"]["identifier"]
        if (o.get("processusUsed") or {}).get("platform") == "PLEIADES" and n.startswith("DS_PHR"):
            e, t = o["eo"]["acquisition"], n.split("_")[2]
            R.append(dict(prise=n, satellite=n.split("_")[1][3:], utc=f"{t[:4]}-{t[4:6]}-{t[6:8]}T{t[8:10]}:{t[10:12]}:{t[12:14]}.{t[14:]}Z", incidence=e["incidenceAngle"], en_travers=e["incidenceAngleAcrossTrack"],
                          en_long=e["incidenceAngleAlongTrack"], soleil_azimut=e["illuminationAzimuthAngle"], soleil_hauteur=e["illuminationElevationAngle"], nuages=o["eo"]["opt"]["cloudCoverPercentage"]))
    d = pd.DataFrame(R).sort_values("utc").reset_index(drop=True)
    # bandes balayées du nord au sud : « en long » incline le mât vers le nord ou le sud, « en travers » vers l'est ou l'ouest
    d["sommet_est_m"], d["sommet_nord_m"] = -HUB * np.tan(np.radians(d.en_travers)), HUB * np.tan(np.radians(d.en_long))
    L = pd.read_csv(OUT + "lectures.csv").dropna(subset=["azimut_lu"])
    top = L.assign(e=L.est - OVER * np.sin(np.radians(L.azimut_lu)), n=L.nord - OVER * np.cos(np.radians(L.azimut_lu))).groupby("image")[["e", "n"]].mean().round(1)
    d["ecart_a_l_image_m"], d["retenue"] = np.nan, False
    for image, (e, n) in top.iterrows():
        q = d[d.utc.str[:4] == image[-4:]]
        d.loc[q.index, "ecart_a_l_image_m"] = np.hypot(q.sommet_est_m - e, q.sommet_nord_m - n).round(1)
        d.loc[d.ecart_a_l_image_m[q.index].idxmin(), "retenue"] = True
    d.round(dict(incidence=2, en_travers=2, en_long=2, soleil_azimut=2, soleil_hauteur=2, nuages=1, sommet_est_m=1, sommet_nord_m=1)).to_csv(OUT + "prises.csv", index=False)
    print(d[["prise", "utc", "ecart_a_l_image_m", "retenue"]].to_string(index=False))


def nord(scada):
    sp = importlib.util.spec_from_file_location("sillages", HERE / "33_north_by_wakes.py")
    m = importlib.util.module_from_spec(sp)
    sys.modules["sillages"] = m
    sp.loader.exec_module(m)
    jobs = [(scada, s, i, *w) for s, w in WINDOWS.items() for i in POS] + [(scada, *BEFORE)]
    with ProcessPoolExecutor(4) as ex:
        R = list(ex.map(m.job, jobs))
    print(pd.DataFrame(R).to_string(index=False))
    json.dump(R, open(OUT + "nord.json", "w"), indent=1, ensure_ascii=False)


def juger(scada, era5):
    S = {k: g.set_index("t").sort_index() for k, g in pd.read_parquet(scada).groupby("Wind_turbine_name")}
    E = pd.read_csv(era5, parse_dates=["datetime"]).drop_duplicates("datetime").set_index("datetime")[["u_100", "v_100"]].resample("10min").interpolate(limit=6)
    P = pd.read_csv(OUT + "prises.csv")
    when = {f"PLEIADES.{u[:4]}": pd.Timestamp(u).tz_localize(None) for u in P[P.retenue].utc}
    north = {(r["scene"], r["turbine"]): r for r in json.load(open(OUT + "nord.json"))}
    old = {(r["scene"].replace("SPOT", "PLEIADES"), r["turbine"]): r for r in json.load(open("results/scada_haute_borne_nord.json"))}
    R = []
    for r in pd.read_csv(OUT + "lectures.csv").dropna(subset=["azimut_lu"]).itertuples():
        t, g = when[r.image], S[r.turbine]
        q = g.loc[[t.floor("10min"), t.ceil("10min")]]
        a, b = q.Ya_avg.values
        turn = float(cd(b, a))
        nac = a + turn * ((t - t.floor("10min")) / pd.Timedelta("10min"))
        e = E.loc[t.round("10min")]
        off = north[r.image, r.turbine]["decalage"]
        row = dict(image=r.image, utc=str(t)[:19], turbine=r.turbine, statut=r.statut, lu=r.azimut_lu, demi_intervalle_90=r.demi_intervalle_90, nacelle_brute=round(float(nac % 360), 1), nord=off,
                   nacelle=round(float((nac - off) % 360), 1), ecart=round(float(cd(r.azimut_lu, nac - off)), 1), ecart_brut=round(float(cd(r.azimut_lu, nac)), 1), rotation_10min=round(turn, 1),
                   balayage=round(float(((q.Ya_max - q.Ya_min) % 360).max()), 1), vent_ms=round(float(q.Ws_avg.mean()), 1), puissance_kw=round(float(q.P_avg.mean())),
                   ecart_meteo=round(float(cd(np.degrees(np.arctan2(-e.u_100, -e.v_100)), nac - off)), 1))
        if (r.image, r.turbine) in old:
            row["ecart_calage_publie"] = round(float(cd(r.azimut_lu, nac - old[r.image, r.turbine]["decalage"])), 1)
        if r.image == "PLEIADES.2013" and r.turbine == BEFORE[1]:
            row["ecart_calage_avant_arret"] = round(float(cd(r.azimut_lu, nac - north[BEFORE[0], r.turbine]["decalage"])), 1)
        R.append(row)
    d = pd.DataFrame(R)
    e = d.ecart.abs()
    alt = d.ecart_calage_publie.fillna(d.ecart).abs()
    ok = lambda x: bool(len(x) >= 5 and x.median() <= 5 and x.max() <= 15)
    out = dict(lectures=len(d), mediane=round(float(e.median()), 1), moyenne=round(float(e.mean()), 1), max=float(e.max()), dans_la_marge=int((e <= d.demi_intervalle_90).sum()), biais=round(float(d.ecart.median()), 1),
               en_rotation=d.turbine[d.rotation_10min.abs() > 15].tolist(), mediane_calage_publie=round(float(alt.median()), 1), max_calage_publie=float(alt.max()), mediane_brute=round(float(d.ecart_brut.abs().median()), 1),
               mediane_meteo=round(float(d.ecart_meteo.abs().median()), 1), max_meteo=float(d.ecart_meteo.abs().max()),
               par_image={k: dict(mediane=round(float(g.ecart.abs().median()), 1), max=float(g.ecart.abs().max())) for k, g in d.groupby("image")}, critere_20=ok(e), critere_20_calage_publie=ok(alt))
    print(d.to_string(index=False), "\n", json.dumps(out, indent=1, ensure_ascii=False))
    d.to_csv(OUT + "ecarts.csv", index=False)
    json.dump(out, open(OUT + "bilan.json", "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "prises", "nord", "juger"])
    ap.add_argument("--work", type=Path)
    ap.add_argument("--scada")
    ap.add_argument("--era5")
    a = ap.parse_args()
    dict(lire=lambda: lire(a.work), prises=prises, nord=lambda: nord(a.scada), juger=lambda: juger(a.scada, a.era5))[a.etape]()
