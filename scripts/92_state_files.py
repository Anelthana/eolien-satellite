"""Des dossiers de l'État vers les images : éoliennes arrêtées ou accidentées de France (règle : docs/protocole_solutions.md, essai 21).

    python scripts/92_state_files.py textes --work dossiers    # réseau, pdftotext, pdftoppm et tesseract (français) -> un texte par document ; relançable
    python scripts/92_state_files.py phrases --work dossiers   # -> phrases.csv : ce que ces documents disent d'une éolienne arrêtée, cassée ou démontée
    python scripts/92_state_files.py juger    # sans réseau, avec data/etats_georisques.csv (documents lus) -> results/etats_bilan.json
"""
import argparse
import collections
import hashlib
import importlib.util
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
KINDS = ("inspection", "mise en demeure", "urgence", "conservatoires", "évaluations")
REACH, LEAST, SUPPORT, TURN, APART, SAME, ENOUGH = 30, 3, 0.8, 40, 30, 20, 10  # km ; machines ; accord ; degrés ; jours ; degrés ; cas jugeables
PAGES = 20  # d'un document scanné
WHAT = re.compile(r"éolienne|aérogén|machine|\bparc\b|\bE ?\d|pale|nacelle|rotor", re.I)
STATE = re.compile(r"à l.arr[êe]t|arr[êe]tée?s?\b(?! (?:préf|minist|du \d|n°))|en panne|hors service|hors tension|indisponib|incendi[ée]|(?:l.|un |d.)incendie (?:de|du|sur|surv|a )|départ de feu|pris feu|calcin|effondr|chute (?:de|d.un)[^.]{0,30}(?:pale|rotor|nacelle|éolienne|élément|morceau)|bris de pale|rupture (?:de|d.une) pale|pale (?:cassée|brisée|arrachée|endommagée|tombée)|détach|démont[ée]|démantel|foudroy|avari|sinistr|accidentée", re.I)


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def wanted():
    """Un document par adresse, avec tous les parcs suivis qu'il touche."""
    d = pd.read_csv(OUT / "georisques_documents.csv.gz", dtype=dict(parc=str, aiot=str)).dropna(subset="url")
    d = d[d.type.fillna("").str.contains("|".join(KINDS))]
    near = d.groupby("url").parc.agg(lambda v: " ".join(sorted(set(v))))
    d = d.drop_duplicates("url").assign(parcs=lambda q: q.url.map(near))
    return d.assign(id=[hashlib.sha256(u.encode()).hexdigest()[:12] for u in d.url])


def textes(a):
    s = sibling("91_stopped")
    folder = a.work
    folder.mkdir(parents=True, exist_ok=True)

    def fetch(r):
        pdf, txt = folder / f"{r.id}.pdf", folder / f"{r.id}.txt"
        if txt.exists():
            return ""
        try:
            pdf.write_bytes(s.ask(r.url))
        except (OSError, HTTPException) as e:
            return f"{r.id} {type(e).__name__}"
        said = s.run("pdftotext", "-layout", pdf, "-")
        if len(said.strip()) < 200:
            s.run("pdftoppm", "-r", 150, "-l", PAGES, "-gray", "-png", pdf, folder / f"{r.id}_p")
            pages = sorted(folder.glob(f"{r.id}_p-*.png"))
            said = "\n".join(s.run("tesseract", q, "-", "-l", "fra", "--psm", 6) for q in pages)
            for q in pages:
                q.unlink()
        txt.write_text(said, encoding="utf-8")
        pdf.unlink()
        return ""
    rows = list(wanted().sort_values("type", key=lambda v: v == "inspection").itertuples())
    with ThreadPoolExecutor(4) as ex:
        lost = [q for q in ex.map(fetch, rows) if q]
    print(len(rows), "documents,", len(lost), "non reçus :", *lost)


def phrases(a):
    d = wanted()
    d = d[[(a.work / f"{i}.txt").exists() for i in d.id]]
    said, seen = {}, collections.defaultdict(set)
    for i in d.id:
        t = re.sub(r"\s+", " ", (a.work / f"{i}.txt").read_text(encoding="utf-8", errors="replace"))
        said[i] = re.split(r"(?<=[.;:!?•➢])\s+(?=[A-ZÉÈÀÊ•\-–\d«*])", t)
        for q in said[i]:
            seen[re.sub(r"[\W\d_]+", "", q.lower())].add(i)
    rows = []
    for r in d.itertuples():
        for k, q in enumerate(said[r.id]):
            if STATE.search(q) and WHAT.search(q) and len(seen[re.sub(r"[\W\d_]+", "", q.lower())]) < 3:
                rows.append(dict(id=r.id, date=r.date, type=r.type, aiot=r.aiot, installation=r.installation, commune=r.commune, parcs=r.parcs, k=k, phrase=q[:700], url=r.url))
    o = pd.DataFrame(rows)
    o.to_csv(a.work / "phrases.csv", index=False)
    print(len(d), "documents lus,", o.id.nunique(), "avec une phrase,", len(o), "phrases")


def diff(a, b):
    return (np.asarray(a, float) - b + 180) % 360 - 180


class Around:
    """La direction des machines non concernées, à moins de 30 km, sur la même prise de vue."""

    def __init__(self, d, places):
        ok = d[(d.statut == "ok") & d.lu.notna()].merge(places[["parc", "m", "lon", "lat"]], on=["parc", "m"])
        self.by = {t: (list(zip(g.parc, g.m, strict=True)), g.lon.to_numpy(), g.lat.to_numpy(), np.radians(g.lu.to_numpy())) for t, g in ok.groupby("t")}
        self.at = places.set_index(["parc", "m"])

    def turn(self, t, who, out):
        """Direction de référence d'une machine sur une image, ou NaN."""
        if t not in self.by:
            return np.nan
        names, lon, lat, lu = self.by[t]
        here = self.at.loc[who]
        near = np.hypot((lon - here.lon) * np.cos(np.radians(here.lat)), lat - here.lat) * 111.195 < REACH
        keep = near & np.array([n not in out for n in names])
        if keep.sum() < LEAST:
            return np.nan
        z = np.exp(1j * lu[keep]).mean()
        return float(np.degrees(np.angle(z)) % 360) if abs(z) >= SUPPORT else np.nan


def pairs(g, around, who, out):
    """Paires de dates lisibles d'une machine : (première, seconde, virage de la référence, écart entre les deux lectures)."""
    seen = [(t, lu, around.turn(t, who, out)) for t, lu in zip(g.t, g.lu, strict=True)]
    seen = sorted(s for s in seen if np.isfinite(s[2]))
    day = [pd.Timestamp(s[0][:10]) for s in seen]
    return [(a[0], b[0], abs(float(diff(a[2], b[2]))), abs(float(diff(a[1], b[1])))) for i, a in enumerate(seen) for j, b in enumerate(seen)
            if j > i and (day[j] - day[i]).days >= APART and abs(diff(a[2], b[2])) > TURN]


def sign(more, less):
    """Test exact apparié, d'un seul côté."""
    n = more + less
    return sum(math.comb(n, k) for k in range(more, n + 1)) / 2**n


def juger(a=None):
    """Critères 39 et 40, et les cas vus, depuis data/etats_georisques.csv et les lectures publiées."""
    d, _, places, _ = sibling("74_france").load()
    e = pd.read_csv(ROOT / "data" / "etats_georisques.csv", dtype=str)
    past, inside = sibling("82_known_accidents"), lambda t, lo, hi: lo <= pd.Timestamp(t[:10]) <= hi
    rows, rng = [], np.random.default_rng(21)
    for r in e[(e.sorte == "accident") & e.parc.notna()].itertuples():
        day, side = pd.Timestamp(r.debut), dict(avant={}, apres={})
        for t, gone in past.missing(d[d.parc == r.parc]).items():
            gap = (pd.Timestamp(t[:10]) - day).days / 30.44
            if -past.MONTHS <= gap < 0 or 0 < gap <= past.MONTHS:
                side["avant" if gap < 0 else "apres"][t] = gone
        rows.append(dict(cas=r.cas, sorte="accident", commune=r.commune, parc=r.parc, date=r.debut, images_avant=len(side["avant"]), images_apres=len(side["apres"]),
                         vu=any(side["apres"].values()), temoin=any(side["avant"].values()), absentes={t: v for t, v in side["apres"].items() if v}))
    around, stops = Around(d, places), []
    for r in e[(e.sorte == "arret") & e.m.notna()].itertuples():
        them = [(r.parc, int(m)) for m in r.m.split()]
        lo, hi, mine = pd.Timestamp(r.debut), pd.Timestamp(r.fin), []
        for who in them:
            g = d[(d.parc == who[0]) & (d.m == who[1]) & (d.statut == "ok")]
            p = pairs(g, around, who, set(them)) if who in around.at.index else []
            during = [q for q in p if inside(q[0], lo, hi) and inside(q[1], lo, hi)]
            off = [q for q in p if not inside(q[0], lo, hi) and not inside(q[1], lo, hi)]
            one = max(during, key=lambda q: q[2], default=None)
            two = min(off, key=lambda q: abs(q[2] - one[2]), default=None) if one else None
            mine.append(dict(m=who[1], paires=len(during), vues=[q[:2] for q in during if q[3] < SAME], pendant=one, dehors=two))
        able = [q for q in mine if q["pendant"] and q["dehors"]]
        pick = able[int(rng.integers(len(able)))] if able else None
        stops.append(dict(cas=r.cas, sorte="arret", commune=r.commune, parc=r.parc, debut=r.debut, fin=r.fin, machines=len(them), jugeables=sum(q["paires"] > 0 for q in mine),
                          vues={q["m"]: q["vues"] for q in mine if q["vues"]}, tiree=pick))
    both = [r for r in rows if r["images_avant"] and r["images_apres"]]
    more, less = (sum(r[x] and not r[y] for r in both) for x, y in (("vu", "temoin"), ("temoin", "vu")))
    drawn = [r["tiree"] for r in stops if r["tiree"]]
    up, down = (sum(q[x][3] < SAME and q[y][3] >= SAME for q in drawn) for x, y in (("pendant", "dehors"), ("dehors", "pendant")))
    say = lambda n, p: "non mesuré" if n < ENOUGH else bool(p < 0.05)  # noqa: E731
    out = dict(accidents=dict(cas=len(rows), jugeables=len(both), vus_apres=sum(r["vu"] for r in both), vus_avant=sum(r["temoin"] for r in both), p=round(sign(more, less), 4)), critere_39=say(len(both), sign(more, less)),
               arrets=dict(cas=int((e.sorte == "arret").sum()), situes=len(stops), jugeables=len(drawn), meme_direction_pendant=sum(q["pendant"][3] < SAME for q in drawn), meme_direction_dehors=sum(q["dehors"][3] < SAME for q in drawn), p=round(sign(up, down), 4)),
               critere_40=say(len(drawn), sign(up, down)), detail=rows + stops)
    if a:
        (OUT / "etats_bilan.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in out.items() if k != "detail"}, ensure_ascii=False, indent=1))
        for r in out["detail"]:
            print(json.dumps(r, ensure_ascii=False))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["textes", "phrases", "juger"])
    ap.add_argument("--work", type=Path, default=Path("dossiers"))
    A = ap.parse_args()
    dict(textes=textes, phrases=phrases, juger=juger)[A.etape](A)
