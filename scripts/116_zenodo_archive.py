"""Garder nos images hors de la machine de calcul, effacée après chaque session : deux dépôts Zenodo, laissés en brouillon.

Rien n'est publié ici : un brouillon reste privé, et seul le responsable peut cliquer « Publish » (définitif, avec un identifiant citable).
Deux sources seulement, toutes deux en CC BY 4.0. Ni Google, ni Esri, ni fMoW. La réserve laser n'y est pas : le script s'arrête si une de ses photos s'y trouve.

python scripts/116_zenodo_archive.py paquets --src DOSSIER --out zenodo     # à blanc, sans rien envoyer. DOSSIER contient pa/ (scripts/59) et preuve/lot34, 36, 38, 39, 41 (essais 34 à 41)
python scripts/116_zenodo_archive.py envoyer --src DOSSIER --out zenodo     # la clé est ajoutée par l'environnement, jamais par ce script
"""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
API = "https://zenodo.org/api/deposit/depositions"
SETS = {
    "espagne": dict(
        title="Aerial photo chips of wind turbines in Spain, with rotor headings measured by airborne lidar",
        description="<p>1,663 photo chips (260 m wide, 0.5 m per pixel, GeoTIFF) of wind turbines in mainland Spain and the Canary Islands, coloured from the PNOA-LiDAR point clouds. For 1,053 of them, <b>orientations.csv</b> gives the rotor heading measured in the same point cloud; 734 were taken at the same moment as the laser. No human checked every chip. Made with the open-source tool eolien.</p>",
        credit="PNOA-LiDAR 2023-2024 CC-BY 4.0 scne.es, © Instituto Geográfico Nacional / CNIG, through Flai's open-lidar-data mirror. Changes: points around each turbine turned into a 0.5 m image."),
    "danemark": dict(
        title="Dated aerial photo chips of Danish wind turbines, 2017-2025, oblique and vertical",
        description="<p>About 45,000 chips of Danish wind turbines cut from the national Skråfoto images: oblique views (640 px) and vertical views (600 px), dated to the second. The tables give the turbine number, position, time and the heading read by the open-source tool eolien. <b>Those headings are machine readings, not ground truth</b>, and no human checked them all.</p>",
        credit="Contains data from Klimadatastyrelsen, Skråfoto (https://dataforsyningen.dk), CC BY 4.0. Changes: crops around each turbine, resampled."),
}


def pack(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for f in files:
            z.write(f, f.name, zipfile.ZIP_STORED if f.suffix == ".jpg" else zipfile.ZIP_DEFLATED, compresslevel=1)
    with zipfile.ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist())) == len(files)


def paquets(src, out):
    """Prépare les tableaux et rend la liste des archives à faire : {dépôt: {nom: photos}}. Les archives ne sont faites qu'à l'envoi, une à la fois : le disque est petit."""
    for k, s in SETS.items():
        (out / k).mkdir(parents=True, exist_ok=True)
        (out / k / "README.txt").write_text(f"{s['title']}\n\n{s['credit']}\n\nLicence: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/\n", encoding="utf-8")
    m = pd.read_csv(src / "pa/machines.csv")
    closed = set(m.id[m.role == "reserve"].str[:13])
    photos = sorted(f for f in (src / "pa/ph").glob("*.tif") if not f.name.startswith("flandre"))
    if any(f.name.split("_")[1] in closed for f in photos):
        sys.exit("une photo de la réserve laser est dans le lot : rien n'est préparé")
    o = pd.read_csv(ROOT / "data/laser_points_orientations.csv")
    assert set(o.id) <= {f.stem for f in photos}
    o.to_csv(out / "espagne/orientations.csv", index=False)
    lots = {}
    for a in (34, 36):
        lots[f"obliques_{a}.zip"] = sorted((src / f"preuve/lot{a}/vues").glob("*.jpg"))
        pd.concat(map(pd.read_csv, sorted((src / f"preuve/lot{a}").glob("lu_*.csv")))).to_csv(out / f"danemark/obliques_{a}.csv", index=False)
    for a in (38, 39, 41):
        lots[f"verticales_{a}.zip"] = sorted((src / f"preuve/lot{a}/sol").glob("*.jpg"))
        pd.concat([pd.read_csv(f).assign(photo=f.stem) for f in sorted((src / f"preuve/lot{a}/lu").glob("*.csv")) if f.stat().st_size > 5]).to_csv(out / f"danemark/verticales_{a}.csv", index=False)
    todo = {"espagne": {"photos.zip": photos}, "danemark": lots}
    for k, v in todo.items():
        print(k, {n: len(f) for n, f in v.items()}, round(sum(x.stat().st_size for f in v.values() for x in f) / 1e9, 2), "Go", flush=True)
    return todo


def envoyer(src, out):
    import requests

    todo = paquets(src, out)
    s = requests.Session()
    s.headers["User-Agent"] = "eolien-research/1.0"
    book = out / "brouillons.json"
    done = json.loads(book.read_text()) if book.exists() else {}
    for k, v in SETS.items():
        if k not in done:
            r = s.post(API, json={}, timeout=60)
            r.raise_for_status()
            done[k] = dict(id=r.json()["id"], bucket=r.json()["links"]["bucket"], page=r.json()["links"]["html"])
            book.write_text(json.dumps(done, indent=1))
        d = done[k]
        meta = dict(upload_type="dataset", title=v["title"], description=v["description"] + f"<p>{v['credit']}</p>", creators=[dict(name="Anelthana")], access_right="open", license="cc-by-4.0", keywords=["wind turbine", "yaw", "aerial imagery"])
        s.put(f"{API}/{d['id']}", json=dict(metadata=meta), timeout=60).raise_for_status()
        there = {f["filename"] for f in s.get(f"{API}/{d['id']}/files", timeout=60).json()}

        def send(f, bucket=d["bucket"]):
            with f.open("rb") as h:
                md5 = hashlib.file_digest(h, "md5").hexdigest()
            with f.open("rb") as h:
                r = s.put(f"{bucket}/{f.name}", data=h, timeout=1800)
            r.raise_for_status()
            if r.json()["checksum"].removeprefix("md5:") != md5:
                sys.exit(f"{f.name} : l'empreinte reçue diffère, relancer")
            print("envoyé et contrôlé", f.name, round(f.stat().st_size / 1e6, 1), "Mo", flush=True)

        for f in sorted((out / k).glob("[!.]*.[ct][sx][vt]")):
            send(f)
        for name, files in todo[k].items():
            if name not in there:  # Zenodo ne garde un fichier que reçu en entier
                pack(out / k / name, files)
                send(out / k / name)
                (out / k / name).unlink()
        print("brouillon à relire :", d["page"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("etape", choices=["paquets", "envoyer"])
    p.add_argument("--src", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    dict(paquets=paquets, envoyer=envoyer)[a.etape](a.src, a.out)
