"""Ligne de commande : ``eolien run`` (scènes), ``sheet`` (planches de contrôle), ``offsets`` (écarts persistants), ``chip`` (vignettes),
``selftest`` (installation)."""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from . import __version__

_ENGINE = None


def _engine(models, threads):
    global _ENGINE
    if _ENGINE is None:
        from .engine import MODELS, Engine
        _ENGINE = Engine(models or MODELS, threads)
    return _ENGINE


def _job(a):
    """Une scène ; une erreur est rapportée sans arrêter le lot."""
    from .pipeline import Settings, process_scene, read_positions, write
    scene, positions, out, opts, models, threads = a
    try:
        rows, rep = process_scene(scene, read_positions(positions), _engine(models, threads), Settings(**opts))
        write(rows, rep, out)
        return dict(scene=scene, ok=True, counts=rep.counts, seconds=rep.seconds, out=f"{out}.geojson", warnings=rep.warnings)
    except Exception as e:
        logging.getLogger("eolien").exception("échec sur %s", scene)
        return dict(scene=scene, ok=False, error=f"{type(e).__name__}: {e}")


def run(a):
    base = dict(use_context=not a.image_only, use_shadow=not a.no_shadow, use_metadata=not a.no_metadata)
    if a.bands:
        base["bands"] = tuple(int(b) for b in a.bands.split(","))
    num = ("off_nadir", "view_azimuth", "hub_height", "wind_from", "wind_speed", "sun_azimuth", "sun_elevation")
    base.update({k: getattr(a, k) for k in num if getattr(a, k) is not None})
    if a.acquired:
        base["acquired"] = a.acquired
    jobs, out = [], Path(a.out)
    if a.manifest:  # colonnes scene, positions et, au choix, les réglages de prise de vue
        root = Path(a.manifest).parent
        for r in csv.DictReader(open(a.manifest, newline="")):
            o = dict(base) | {k: float(r[k]) for k in num if r.get(k)}
            if r.get("acquired"):
                o["acquired"] = r["acquired"]
            p = r.get("positions") or a.positions
            jobs.append((str(root / r["scene"]), str(root / p) if r.get("positions") else p, str(out / Path(r["scene"]).stem), o, a.models, a.threads))
    else:
        if not a.positions:
            sys.exit("--positions est obligatoire sans --manifest")
        jobs = [(s, a.positions, str(out / Path(s).stem), base, a.models, a.threads) for s in a.scenes]
    if not jobs:
        sys.exit("aucune scène à traiter")
    if len({j[2] for j in jobs}) < len(jobs):
        sys.exit("deux scènes portent le même nom de fichier : leurs résultats s'écraseraient")
    if a.workers > 1:
        with ProcessPoolExecutor(min(a.workers, len(jobs)), get_context("spawn")) as ex:  # « fork » peut bloquer un programme qui a déjà des fils
            res = list(ex.map(_job, jobs))
    else:
        res = [_job(j) for j in jobs]
    for r in res:
        print(json.dumps(r, ensure_ascii=False))
    return 0 if all(r["ok"] for r in res) else 1


def chip(a):
    import cv2

    from .engine import stretch
    e, bad = _engine(a.models, a.threads), 0
    print("fichier\tazimut\tconfiance\tprésence")
    for f in a.images:
        im = cv2.imread(f, cv2.IMREAD_UNCHANGED)
        if im is None or min(im.shape[:2]) * a.gsd < 60:
            print(f"{f}\t-\t-\t- ({'illisible' if im is None else 'vignette trop petite, 60 m au moins'})")
            bad += 1
            continue
        im = stretch(im if im.ndim == 3 else im[..., None].repeat(3, 2))[..., :3]
        r = e.predict([im], a.gsd)
        print(f"{f}\t{r['yaw'][0]:.1f}\t{r['conf'][0]:.2f}\t{r['presence'][0]:.2f}")
    return 1 if bad else 0


def sheet(a):
    from .sheet import sheets
    for f in a.reports:
        for p in sheets(f, a.status.split(","), a.scene):
            print(p)
    return 0


def offsets(a):
    from .offsets import dates_needed, write
    from .offsets import offsets as measure
    rows, sigma = measure(a.results)
    write(rows, a.out)
    found = [r for r in rows if r["verdict"] == "écart persistant"]
    print(json.dumps(dict(machines=len(rows), scenes=len(a.results), dispersion_deg=round(sigma, 1), ecarts_persistants=[r["id"] for r in found],
                          dates_pour_detecter={f"{d} deg": dates_needed(d, sigma, len(rows)) for d in (5, 10, 15)}, out=a.out), ensure_ascii=False))
    return 0


def check(a):
    from .selftest import selftest
    ok, detail = selftest(_engine(a.models, a.threads))
    print(json.dumps(dict(ok=ok) | detail, ensure_ascii=False))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="eolien", description="Azimut des éoliennes par imagerie satellitaire ou aérienne.")
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="scènes GeoTIFF + positions -> GeoJSON, CSV, rapport")
    r.add_argument("scenes", nargs="*")
    r.add_argument("--positions", help="CSV (id, lon, lat, et au choix hub_height) ou GeoJSON, WGS 84")
    r.add_argument("--manifest", help="CSV : une ligne par scène (scene, positions, off_nadir, view_azimuth, wind_from...)")
    r.add_argument("--out", required=True, help="dossier de sortie")
    r.add_argument("--bands", help="rouge,vert,bleu (défaut 1,2,3) ou une seule bande")
    r.add_argument("--off-nadir", type=float)
    r.add_argument("--view-azimuth", type=float)
    r.add_argument("--hub-height", type=float)
    r.add_argument("--acquired", help="date et heure de prise de vue, UTC (ex. 2024-03-07T17:32:00Z) : lecture de l'ombre")
    r.add_argument("--sun-azimuth", type=float, help="à la place de --acquired")
    r.add_argument("--sun-elevation", type=float)
    r.add_argument("--wind-from", type=float)
    r.add_argument("--wind-speed", type=float)
    r.add_argument("--image-only", action="store_true", help="n'utilise ni le parc ni le vent")
    r.add_argument("--no-shadow", action="store_true", help="ne lit pas l'ombre")
    r.add_argument("--no-metadata", action="store_true", help="ignore les fichiers du fournisseur livrés à côté de l'image")
    r.add_argument("--workers", type=int, default=1, help="scènes traitées en parallèle")
    r.set_defaults(fn=run)
    p = sub.add_parser("sheet", help="planches de contrôle : image, ombre redressée et azimut lu, pour vérifier à l'œil")
    p.add_argument("reports", nargs="+", help="fichiers .report.json écrits par « eolien run »")
    p.add_argument("--status", default="review", help="statuts à montrer, séparés par des virgules (défaut : review)")
    p.add_argument("--scene", help="image, si elle n'est plus à l'endroit noté dans le rapport")
    p.set_defaults(fn=sheet)
    o = sub.add_parser("offsets", help="machines tournées autrement que leur parc, date après date")
    o.add_argument("results", nargs="+", help="CSV écrits par « eolien run », un par date, mêmes positions")
    o.add_argument("--out", default="offsets.csv")
    o.set_defaults(fn=offsets)
    c = sub.add_parser("chip", help="vignettes nord en haut, centrées sur une éolienne")
    c.add_argument("images", nargs="+")
    c.add_argument("--gsd", type=float, required=True, help="mètres par pixel")
    c.set_defaults(fn=chip)
    k = sub.add_parser("selftest", help="contrôle l'installation sur une scène simulée")
    k.set_defaults(fn=check)
    for p in (r, c, k):
        p.add_argument("--models", help="dossier des modèles ONNX")
        p.add_argument("--threads", type=int, default=0)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
