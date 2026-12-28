"""Ligne de commande : ``eolien run`` (scènes), ``find`` (recherche sans liste de positions), ``sheet`` (planches de contrôle), ``offsets``
(écarts persistants), ``chip`` (vignettes), ``selftest`` (installation)."""
from __future__ import annotations

import argparse
import json
import logging
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from . import __version__
from .tables import number, read_table

_ENGINE = None
NUMBERS = ("off_nadir", "view_azimuth", "hub_height", "wind_from", "wind_speed", "sun_azimuth", "sun_elevation")


def _engine(models, threads):
    global _ENGINE
    if _ENGINE is None:
        from .engine import MODELS, Engine
        _ENGINE = Engine(models or MODELS, threads)
    return _ENGINE


def _job(a):
    """Une scène ; une erreur est rapportée sans arrêter le lot."""
    from .pipeline import Settings, process_scene, read_positions, write
    from .search import find as search
    from .search import trusted
    scene, positions, out, opts, models, threads = a
    try:
        engine, s, note = _engine(models, threads), Settings(**opts), []
        if positions:
            where = read_positions(positions)
        else:
            found, about = search(scene, engine, s)
            where = trusted(found, about)
            note = [*about["warnings"], f"aucune liste de positions : {len(where)} éoliennes cherchées et trouvées dans l'image"]
        if not where:
            note.append("liste de positions vide : rien à lire")
        rows, rep = process_scene(scene, where, engine, s)
        rep.warnings += note
        write(rows, rep, out)
        return dict(scene=scene, ok=True, counts=rep.counts, seconds=rep.seconds, out=f"{out}.geojson", warnings=rep.warnings)
    except Exception as e:
        logging.getLogger("eolien").exception("échec sur %s", scene)
        return dict(scene=scene, ok=False, error=f"{type(e).__name__}: {e}")


def _bands(text):
    """« 4,3,2 » -> (4, 3, 2)."""
    b = tuple(int(k) for k in text.split(",")) if text.replace(",", "").strip().isdigit() else ()
    if len(b) not in (1, 3) or min(b) < 1:
        raise argparse.ArgumentTypeError(f"« {text} » : une bande ou trois attendues, comptées à partir de 1 ; exemple : 4,3,2")
    return b


def _settings(a):
    """Réglages de prise de vue donnés en ligne de commande, communs à ``run`` et ``find``."""
    from .pipeline import Settings
    base = dict(use_shadow=not a.no_shadow, use_metadata=not a.no_metadata) | {k: getattr(a, k) for k in NUMBERS if getattr(a, k, None) is not None}
    if a.close_up:
        base["close_up"] = a.close_up
    if a.bands:
        base["bands"] = a.bands
    if a.acquired:
        base["acquired"] = a.acquired
    Settings(**base).check()  # une faute de frappe se voit tout de suite, pas scène après scène
    return base


def run(a):
    base = _settings(a) | dict(use_context=not a.image_only)
    jobs, out = [], Path(a.out)
    if a.manifest:  # colonnes scene, positions et, au choix, les réglages de prise de vue
        root = Path(a.manifest).parent
        names, rows = read_table(a.manifest)
        if "scene" not in names:
            sys.exit(f"{a.manifest} : colonne scene attendue, trouvé {names}")
        for line, r in rows:
            o = dict(base) | {k: number(r[k], f"{a.manifest}, ligne {line}") for k in NUMBERS if r.get(k)}
            if r.get("acquired"):
                o["acquired"] = r["acquired"]
            p = str(root / r["positions"]) if r.get("positions") else a.positions
            scene = r["scene"] if "://" in r["scene"] else str(root / r["scene"])  # une adresse n'est pas un chemin relatif
            jobs.append((scene, p, str(out / Path(r["scene"]).stem), o, a.models, a.threads))
    else:
        jobs = [(s, a.positions, str(out / Path(s).stem), base, a.models, a.threads) for s in a.scenes]
    if not jobs:
        sys.exit("aucune scène à traiter")
    if len({j[2] for j in jobs}) < len(jobs):
        sys.exit("deux scènes portent le même nom de fichier : leurs résultats s'écraseraient")
    given = {Path(f).resolve() for j in jobs for f in (j[0], j[1], a.manifest) if f and "://" not in f}
    if lost := [f"{j[2]}{end}" for j in jobs for end in (".csv", ".geojson", ".report.json") if Path(f"{j[2]}{end}").resolve() in given]:
        sys.exit(f"le résultat {lost[0]} remplacerait un fichier que vous donnez à lire : changez --out")
    done = [j for j in jobs if Path(f"{j[2]}.report.json").exists()]
    if done and not (a.resume or a.overwrite):
        sys.exit(f"{len(done)} scène(s) sur {len(jobs)} ont déjà un résultat dans {out} (dont {Path(done[0][2]).name}) : --resume ne lit que les autres, --overwrite les remplace, ou changez --out")
    if done and a.resume:
        print(f"{len(done)} scène(s) déjà faites, gardées telles quelles ; {len(jobs) - len(done)} à lire", file=sys.stderr)
        jobs = [j for j in jobs if j not in done]
        if not jobs:
            return 0
    if a.workers > 1:
        with ProcessPoolExecutor(min(a.workers, len(jobs)), get_context("spawn")) as ex:  # « fork » peut bloquer un programme qui a déjà des fils
            res = list(ex.map(_job, jobs))
    else:
        res = [_job(j) for j in jobs]
    for r in res:
        print(json.dumps(r, ensure_ascii=False))
    return 0 if all(r["ok"] for r in res) else 1


def find(a):
    from .pipeline import Settings
    from .search import find as search
    from .search import trusted, write
    rows, rep = search(a.scene, _engine(a.models, a.threads), Settings(**_settings(a)))
    kept = rows if a.all else trusted(rows, rep)
    write(kept, a.out)
    print(json.dumps(rep | dict(written=len(kept), out=a.out), ensure_ascii=False))
    return 0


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
    r.add_argument("--positions", help="CSV (id, lon, lat, et au choix hub_height) ou GeoJSON, WGS 84 ; sans liste, les éoliennes sont cherchées dans l'image (à l'essai)")
    r.add_argument("--manifest", help="CSV : une ligne par scène (scene, positions, off_nadir, view_azimuth, wind_from...)")
    r.add_argument("--out", required=True, help="dossier de sortie")
    r.add_argument("--hub-height", type=float)
    r.add_argument("--wind-from", type=float)
    r.add_argument("--wind-speed", type=float)
    r.add_argument("--image-only", action="store_true", help="n'utilise ni le parc ni le vent")
    r.add_argument("--workers", type=int, default=1, help="scènes traitées en parallèle")
    again = r.add_mutually_exclusive_group()
    again.add_argument("--resume", action="store_true", help="reprend un lot interrompu : ne lit que les scènes sans résultat dans --out")
    again.add_argument("--overwrite", action="store_true", help="relit tout et remplace les résultats déjà présents dans --out")
    r.set_defaults(fn=run)
    f = sub.add_parser("find", help="(à l'essai) cherche les éoliennes d'une scène, sans liste -> fichier de positions pour « eolien run »")
    f.add_argument("scene")
    f.add_argument("--out", required=True, help="CSV de positions à écrire")
    f.add_argument("--all", action="store_true", help="garde aussi les candidates que leur ombre n'a pas confirmées")
    f.set_defaults(fn=find)
    for p in (r, f):
        p.add_argument("--bands", type=_bands, help="rouge,vert,bleu (défaut 1,2,3) ou une seule bande")
        p.add_argument("--off-nadir", type=float)
        p.add_argument("--view-azimuth", type=float)
        p.add_argument("--acquired", help="date et heure de prise de vue, UTC (ex. 2024-03-07T17:32:00Z) : lecture de l'ombre")
        p.add_argument("--sun-azimuth", type=float, help="à la place de --acquired")
        p.add_argument("--sun-elevation", type=float)
        p.add_argument("--no-shadow", action="store_true", help="ne lit pas l'ombre")
        p.add_argument("--close-up", type=float, help="seconde lecture des machines refusées, cadrées ce nombre de fois plus serré (examiné : 1.7) ; éteinte par défaut")
        p.add_argument("--no-metadata", action="store_true", help="ignore les fichiers du fournisseur livrés à côté de l'image")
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
    for p in (r, f, c, k):
        p.add_argument("--models", help="dossier des modèles ONNX")
        p.add_argument("--threads", type=int, default=0)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    try:
        return a.fn(a)
    except (OSError, ValueError) as e:  # fichier absent, image illisible, réglage impossible : une phrase suffit ; --verbose montre tout
        if a.verbose:
            raise
        print(f"eolien {a.cmd} : " + (f"fichier introuvable : {e.filename}" if isinstance(e, FileNotFoundError) and e.filename else str(e)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
