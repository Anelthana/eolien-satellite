"""Les accidents publics d'éoliennes se voient-ils dans les lectures ? (docs/protocole_france.md, « Vérification par les accidents publics »).

    python scripts/82_known_accidents.py communes     # commune de chaque machine, par le géocodeur de l'IGN -> results/france_communes.csv
    python scripts/82_known_accidents.py bilan        # sans image -> results/france_accidents.json
    python scripts/82_known_accidents.py planche      # cinq machines avant, pendant et après -> docs/france_disparues.jpg

Liste des accidents : data/accidents_eoliennes.csv (base publique ARIA). Lectures : 74_france.py.
"""
import argparse
import importlib.util
import json
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WHERE, AGENT = "https://data.geopf.fr/geocodage/reverse?lon={}&lat={}&index=parcel&limit=1", {"User-Agent": "eolien-research/1.0"}
MONTHS, LEAST, SHARE = 18, 4, 0.8  # images regardées avant et après ; voisines jugées, et part vue


SHOWN = [("Bouin", "299_1", 1, ("ORTHOPHOTOS2016", "ORTHOPHOTOS2019", "ORTHOPHOTOS2022")), ("La Limouziniere", "398_1", 4, ("ORTHOPHOTOS2013", "ORTHOPHOTOS2020", "ORTHOPHOTOS2022")),
         ("Ambon", "383_1", 7, ("ORTHOPHOTOS2019", "ORTHO-SAT.SPOT.2020", "ORTHOPHOTOS2024")), ("Santilly", "738_1", 3, ("ORTHOPHOTOS2020", "ORTHOPHOTOS2023", "ORTHOPHOTOS.RVB-EXPRESS.2026")),
         ("St-Georges-sur-Arnon", "712_1", 3, ("ORTHOPHOTOS2020", "ORTHOPHOTOS2023", "ORTHOPHOTOS.RVB-EXPRESS.2026"))]


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def plain(name):
    """Nom de commune sans accent, tiret ni majuscule."""
    return unicodedata.normalize("NFD", str(name)).encode("ascii", "ignore").decode().lower().replace("-", " ").replace("'", " ").strip()


def town(r):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(WHERE.format(r.lon, r.lat), headers=AGENT), timeout=30) as f:
                g = json.load(f)["features"]
            q = g[0]["properties"] if g else {}
            return dict(parc=r.parc, m=r.m, commune=q.get("city"), departement=q.get("departmentcode"))
        except OSError:
            time.sleep(1 + k)
    return dict(parc=r.parc, m=r.m, commune=None, departement=None)


def communes(a):
    d = pd.read_csv(ROOT / "results" / "france_machines.csv", dtype=dict(parc=str))
    with ThreadPoolExecutor(6) as ex:
        t = pd.DataFrame(ex.map(town, d.itertuples()))
    t.to_csv(ROOT / "results" / "france_communes.csv", index=False)
    print(len(t), "machines ;", t.commune.isna().sum(), "sans commune")


def missing(g):
    """(image, machine) : une machine déjà lue est jugée absente pendant que ses voisines déjà lues sont vues ; et le nombre d'images où la question se pose."""
    days, machines = np.unique(g.t), np.unique(g.m)
    st = g.pivot_table(index="m", columns="t", values="statut", aggfunc="first").reindex(index=machines, columns=days).to_numpy(object)
    seen, read = np.isin(st, ["ok", "review"]), st == "ok"
    known = (np.cumsum(read, 1) - read >= 1) & np.isin(st, ["ok", "review", "no_turbine"])
    out = {}
    for k, day in enumerate(days):
        i = np.flatnonzero(known[:, k])
        if len(i) > LEAST:
            out[day] = [int(machines[j]) for j in i if st[j, k] == "no_turbine" and seen[i[i != j], k].mean() >= SHARE]
    return out


def count(d, source="accidents_eoliennes.csv"):
    """Pour chaque accident de la liste : une machine manque-t-elle sur les images d'après, et sur celles d'avant ?"""
    where = pd.read_csv(ROOT / "results" / "france_communes.csv", dtype=dict(parc=str, departement=str))
    where["nom"] = where.commune.map(plain)
    events = pd.read_csv(ROOT / "data" / source, dtype=str)
    absent = {parc: missing(g) for parc, g in d.groupby("parc")}
    rows = []
    for e in events.itertuples():
        day = pd.Timestamp(e.date)
        here = where[(where.nom == plain(e.commune)) & (where.departement == e.departement)]
        around = {"avant": {}, "apres": {}}
        for parc in here.parc.unique():
            mine = set(here[here.parc == parc].m)
            for t, gone in absent.get(parc, {}).items():
                gap = (pd.Timestamp(t[:10]) - day).days / 30.44
                side = "avant" if -MONTHS <= gap < 0 else "apres" if 0 < gap <= MONTHS else None
                if side:
                    around[side][f"{parc} {t}"] = [m for m in gone if m in mine]
        rows.append(dict(aria=e.aria if isinstance(e.aria, str) else None, date=e.date, commune=e.commune, type=e.type, machines_suivies=len(here),
                         images_apres=len(around["apres"]), vu=any(around["apres"].values()), images_avant=len(around["avant"]), temoin=any(around["avant"].values()),
                         absentes={k: v for k, v in around["apres"].items() if v}, absentes_avant={k: v for k, v in around["avant"].items() if v}))
    judged = [r for r in rows if r["images_apres"]]
    every = [bool(v) for q in absent.values() for v in q.values()]
    return dict(accidents=len(rows), dans_un_parc_suivi=sum(r["machines_suivies"] > 0 for r in rows), jugeables=len(judged),
                vus={k: [sum(r["vu"] for r in judged if r["type"] == k), sum(r["type"] == k for r in judged)] for k in sorted({r["type"] for r in judged})},
                temoin_avant=[sum(r["temoin"] for r in judged if r["images_avant"]), sum(r["images_avant"] > 0 for r in judged)],
                images_de_l_etude=len(every), part_des_images_avec_une_absente=round(float(np.mean(every)), 3), detail=rows)


def bilan(a):
    out = count(sibling("74_france").load()[0])
    (ROOT / "results" / "france_accidents.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "detail"}, ensure_ascii=False, indent=1))
    for r in [q for q in out["detail"] if q["images_apres"]]:
        print(r["date"], r["commune"], r["type"], "|", r["machines_suivies"], "machines |", r["images_apres"], "images après :", "VU" if r["vu"] else "non", r["absentes"], "| avant :", r["absentes_avant"] or "rien")


def planche(a):
    """Une colonne par machine : avant, pendant l'absence, dernière photo. Images : IGN, Licence Ouverte."""
    import cv2
    eye, side = sibling("80_blind_eye"), 300
    at = pd.read_csv(ROOT / "results" / "france_machines.csv", dtype=dict(parc=str)).set_index(["parc", "m"])
    columns = []
    for name, parc, m, layers in SHOWN:
        cells = []
        for layer in layers:
            im = cv2.resize(eye.photo("ign", f"ORTHOIMAGERY.{layer}", at.lon[(parc, m)], at.lat[(parc, m)], 65), (side, side), interpolation=cv2.INTER_AREA)
            text = f"{name} {layer[-4:]}" + (" (satellite)" if "SPOT" in layer else "")
            im[:26] = 0
            cv2.putText(im, text, (7, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            cells.append(cv2.copyMakeBorder(im, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(255, 255, 255)))
        columns.append(np.vstack(cells))
    cv2.imwrite(str(ROOT / "docs" / "france_disparues.jpg"), np.hstack(columns), [cv2.IMWRITE_JPEG_QUALITY, 88])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["communes", "bilan", "planche"])
    A = ap.parse_args()
    dict(communes=communes, bilan=bilan, planche=planche)[A.etape](A)
