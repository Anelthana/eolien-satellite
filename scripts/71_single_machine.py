"""Une machine seule dans son image, sans angle de visée : l'outil lit-il la bonne ? (docs/protocole_solutions.md, essai 9)

Avec trois machines ou plus, l'inclinaison des mâts est votée par tout le parc. Avec une seule, l'outil prend le moyeu le plus vraisemblable jusqu'à 112 m du pied : sur une photo de
l'IGN, il a préféré un croisement de traces de tracteur, à 84 m de la machine. Ici, chaque machine est lue avec son parc, puis seule, de deux ou trois façons :
  livre     l'outil livré, sans rien lui dire ;
  corrige   regarder d'abord autour du pied, et ne chercher plus loin que si rien n'y est net (essai, pas dans l'outil livré) ;
  vertical  l'outil livré, à qui l'on dit que la photo est prise à la verticale (photos d'avion seulement).

    python scripts/71_single_machine.py avion       # photos de l'essai 8 (results/annuel_lectures.csv) -> results/seule_avion.csv
    python scripts/71_single_machine.py satellite   # vues Maxar datées de data/satellite_vues.csv, lues à distance -> results/seule_satellite.csv
    python scripts/71_single_machine.py france      # machines de data/ign_turbines.csv tirées au sort, sans tri, photo actuelle de l'IGN -> results/seule_france.csv
    python scripts/71_single_machine.py bilan       # sans image -> results/seule_bilan.json

En France, pas de lecture de référence : les 516 lectures acceptées ont été regardées une par une, à l'œil, par l'IA (results/seule_oeil.csv).
"""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import multiprocessing
import os
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
AERIAL, SPACE, FRANCE, EYES, REPORT = (ROOT / "results" / f for f in ("seule_avion.csv", "seule_satellite.csv", "seule_france.csv", "seule_oeil.csv", "seule_bilan.json"))
IGN = ("https://data.geopf.fr/wms-r/wms", 2154, "HR.ORTHOIMAGERY.ORTHOPHOTOS")
CLEAR, AHEAD = 0.5, 0.3  # moyeu vu autour du pied : vraisemblance exigée, et avance sur le meilleur rival
AGREED, SAME = 0.8, 20.0  # la lecture faite avec le parc sert de référence si le parc est d'accord avec lui-même, et la machine avec lui
WRONG = 30.0  # degrés : au-delà, ce n'est pas une imprécision, la machine lue n'est pas la bonne ou elle est lue à l'envers ; mètres : le moyeu lu est ailleurs
LOW = 0.92  # confiance : seuil regardé après coup
OUT = dict(statut="status", lu="yaw_deg", confiance="confidence", est="hub_east_m", nord="hub_north_m")
ENGINE = None


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def near_first(engine, chips, gsd):
    """``lean.measure``, sauf qu'une ou deux machines sont d'abord cherchées autour de leur pied."""
    from eolien import lean
    if len(chips) < 3:
        best = lean.common_shift(*lean.candidates(engine, chips, gsd, lean.STEPS[:1]))
        if best[2] >= CLEAR and best[2] - best[3] >= AHEAD:
            return best
    return lean.measure(engine, chips, gsd)


def start():
    global ENGINE
    from eolien.engine import Engine
    ENGINE = Engine(threads=1)


def alone(path, spot, ways, **known):
    """La machine lue seule, de chaque façon. ``known`` : heure de prise, si elle est connue."""
    from eolien import lean, pipeline
    out = {}
    for way in ways:
        pipeline.measure = near_first if way == "corrige" else lean.measure
        try:
            angle = dict(off_nadir=0.0, view_azimuth=0.0) if way == "vertical" else {}
            r = pipeline.process_scene(path, [spot], ENGINE, pipeline.Settings(use_metadata=False, **known, **angle))[0][0]
        finally:
            pipeline.measure = lean.measure
        out |= {f"{way}_{k}": r[v] for k, v in OUT.items()}
    return out


def aerial(job):
    """Une photo d'avion de 320 m de côté autour d'une machine, sans heure."""
    import rasterio
    from pyproj import Transformer
    from rasterio.transform import from_origin
    folder, q = job
    y = sibling("67_yearly_photos")
    url, epsg, _ = IGN if q["source"] == "fr" else y.SOURCES[q["source"]]
    x, z = Transformer.from_crs(4326, epsg, always_xy=True).transform(q["lon"], q["lat"])
    x0, y1, n = np.floor(x - y.HALF), np.ceil(z + y.HALF), round(2 * y.HALF / y.GSD)
    a = y.picture(url, q["photo"], epsg, x0, y1, 2 * y.HALF)
    if a is None:
        return []
    path = folder / f"{q['id']}_{q['photo']}.tif"
    with rasterio.open(path, "w", driver="GTiff", width=n, height=n, count=3, dtype="uint8", crs=f"EPSG:{epsg}", transform=from_origin(x0, y1, y.GSD, y.GSD)) as f:
        f.write(a.transpose(2, 0, 1))
    try:
        return [q | alone(path, dict(id="0", lon=q["lon"], lat=q["lat"]), ("livre", "corrige", "vertical"))]
    finally:
        path.unlink()


def space(job):
    """Une image satellite datée : ses machines lues ensemble, puis celles dont la lecture est sûre, chacune seule."""
    from eolien import pipeline
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="3")
    image, date, passage, spots = job
    rows, rep = pipeline.process_scene("/vsicurl/" + image, spots, ENGINE, pipeline.Settings(use_metadata=False, acquired=date))
    lean = rep.mast_lean_m
    return [dict(source="Maxar", passage=passage, date=date, id=r["id"], lon=r["lon"], lat=r["lat"], lu=r["yaw_deg"], est=r["hub_east_m"], nord=r["hub_north_m"], penche_est=lean[0], penche_nord=lean[1])
            | alone("/vsicurl/" + image, p, ("livre", "corrige"), acquired=date)
            for p, r in zip(spots, rows) if r["status"] == "ok" and (r["site_support"] or 0) >= AGREED and abs(r["deviation_deg"]) <= SAME]


def lire(a):
    if a.etape == "avion":  # une photo tirée au sort par machine, parmi celles où tout le parc a été lu d'accord
        d = pd.read_csv(sibling("67_yearly_photos").READINGS)
        d = d[(d.statut == "ok") & (d.accord >= AGREED) & (d.ecart_outil.abs() <= SAME)].sample(frac=1, random_state=0).drop_duplicates("id").head(a.machines)
        a.work.mkdir(parents=True, exist_ok=True)
        how, jobs, to, by = aerial, [(a.work, q) for q in d[["parc", "source", "photo", "id", "lon", "lat", "lu", "est", "nord", "penche_est", "penche_nord"]].to_dict("records")], AERIAL, ["parc", "photo", "id"]
    elif a.etape == "france":
        d = pd.read_csv(ROOT / "data/ign_turbines.csv").sample(a.machines, random_state=0).assign(source="fr", photo=IGN[2])
        a.work.mkdir(parents=True, exist_ok=True)
        how, jobs, to, by = aerial, [(a.work, q) for q in d[["source", "photo", "id", "lon", "lat"]].to_dict("records")], FRANCE, ["id"]
    else:
        d = pd.read_csv(ROOT / "data/satellite_vues.csv")
        d = d[d.source.str.startswith("Maxar")]
        groups = [(k, g) for k, g in d.groupby(["image", "date", "passage"]) if len(g) >= 4]
        how, jobs, to, by = space, [(i, t[:19] + "Z", p, [dict(id=m, lon=x, lat=y) for m, x, y in zip(g.machine, g.lon, g.lat)]) for (i, t, p), g in groups], SPACE, ["passage", "date", "id"]
    rows = []
    with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn"), initializer=start) as ex:
        for f in [ex.submit(how, j) for j in jobs]:
            if f.exception():  # panne du serveur : les autres images comptent quand même
                print("image perdue :", f.exception(), flush=True)
            else:
                rows += f.result()
    out = pd.DataFrame(rows)
    out = out.round({c: 6 if c in ("lon", "lat") else 2 if c.endswith("confiance") else 1 for c in out.select_dtypes("number")}).sort_values(by)
    out.to_csv(to, index=False)
    print(len(out), "machines")


# --- le bilan --------------------------------------------------------------------------------------------------------------------------------------------------------

def compare(d):
    out = dict(machines=len(d))
    for way in ("livre", "corrige", "vertical"):
        if way + "_lu" in d:
            ok, gap = (d[way + "_statut"] == "ok").to_numpy(), np.abs(diff(d[way + "_lu"].to_numpy(), d.lu.to_numpy()))
            away = np.hypot(d[way + "_est"] - d.est, d[way + "_nord"] - d.nord).to_numpy() > WRONG
            out[way] = dict(acceptees=int(ok.sum()), fausses=int((ok & (gap > WRONG)).sum()), dont_moyeu_ailleurs=int((ok & (gap > WRONG) & away).sum()),
                            part_fausse=round(float((gap[ok] > WRONG).mean()), 4), ecart_median=round(float(np.median(gap[ok])), 1))
    return out


def share(k, n, z=1.96):
    """Intervalle à 95 % d'une proportion (Wilson)."""
    m, w = (k + z * z / 2) / (n + z * z), z / (n + z * z) * np.sqrt(k * (n - k) / n + z * z / 4)
    return [round(float(m - w), 4), round(float(m + w), 4)]


def france():
    d = pd.read_csv(FRANCE).merge(pd.read_csv(EYES), on="id", how="left")
    ok = {w: d[w + "_statut"] == "ok" for w in ("livre", "corrige", "vertical")}
    wrong, planned = d.jugement.notna() & (d.jugement != "juste"), d.groupe.isin(["désaccord", "tirée au sort"])
    out = dict(photos=len(d), regardees=int(d.jugement.notna().sum()))
    for way, k in ok.items():
        n, bad = int(k.sum()), int((k & wrong).sum())
        out[way] = dict(acceptees=n, fausses=bad, a_l_envers=int((k & (d.jugement == "à l'envers")).sum()), pas_une_machine=int((k & (d.jugement == "pas une machine")).sum()), part_fausse=round(bad / n, 4), intervalle_95=share(bad, n))
    low = ok["livre"] & (d.livre_confiance < LOW)
    return out | dict(echantillon_prevu=dict(regardees=int(planned.sum()), fausses=int((planned & wrong).sum())), confiance_sous_0_92=dict(lectures=int(low.sum()), fausses=int((low & wrong).sum())),
                      critere_17=2 * out["corrige"]["fausses"] <= out["livre"]["fausses"], critere_18=2 * out["vertical"]["fausses"] <= out["livre"]["fausses"])


def bilan():
    a, s = pd.read_csv(AERIAL), pd.read_csv(SPACE)
    leaning = np.hypot(s.penche_est, s.penche_nord)
    return dict(photos_d_avion=compare(a), par_pays={k: compare(g) for k, g in a.groupby("source")}, satellite=compare(s),
                satellite_mats_penches_de_plus_de_40_m=compare(s[leaning > 40]), france=france())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["avion", "satellite", "france", "bilan"])
    ap.add_argument("--machines", type=int, default=1200)
    ap.add_argument("--work", type=Path, default=Path("seule"))
    ap.add_argument("--processus", type=int, default=4)
    A = ap.parse_args()
    if A.etape == "bilan":
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
        print(json.dumps(B, indent=1, ensure_ascii=False))
    else:
        lire(A)
