"""Une éolienne que l'État dit arrêtée regarde-t-elle ailleurs que ses voisines, sur une seule image ? (docs/protocole_solutions.md, essai 22).

    python scripts/93_one_image.py vignettes --work vignettes22    # réseau : planches tournées au sort, à lire à l'aveugle -> results/une_image_oeil.csv
    python scripts/93_one_image.py controle --work controle22      # réseau, après coup : les machines de travers après un accident -> results/une_image_controle_oeil.csv
    python scripts/93_one_image.py montrer    # réseau -> docs/arretees_france.jpg
    python scripts/93_one_image.py juger      # sans réseau -> results/une_image_bilan.json
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
OFF, LEAST, SUPPORT, MONTHS, ENOUGH = 40, 3, 0.8, 18, 10  # degrés ; machines ; accord ; mois ; parcs jugeables
EYE, AGREE = 20, 30  # œil contre outil ; voisines entre elles (degrés)
CASES = [("Beaucaire n° 3", "213_1", 2, "2024-03-21T10:10:31Z SPOT.2024", (1, 3, 4)), ("Beaucaire n° 5", "213_1", 0, "2024-03-21T10:10:31Z SPOT.2024", (1, 3, 4)),
         ("Framerville E15", "1216_1", 14, "2024-06-24T10:27:18Z SPOT.2024", (12, 10, 7, 4))]
MIX = 9  # vignettes d'autres parcs


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def diff(a, b):
    return (np.asarray(a, float) - b + 180) % 360 - 180


def middle(v):
    """Direction moyenne et accord."""
    z = np.exp(1j * np.radians(np.asarray(v, float))).mean() if len(v) else 0
    return float(np.degrees(np.angle(z)) % 360), float(abs(z))


def askew(g):
    """Sur une prise de vue d'un parc : écart de chaque machine à la moyenne des autres, si elles sont assez nombreuses et d'accord."""
    g, out = g[(g.statut == "ok") & g.lu.notna()], {}
    for m, lu in zip(g.m, g.lu, strict=True):
        way, agree = middle(g.lu[g.m != m])
        if len(g) > LEAST and agree >= SUPPORT:
            out[int(m)] = float(diff(lu, way))
    return out


def dated(t):
    """L'année seule est écrite « 1er juillet » ou « 1er janvier », sans heure."""
    day = t.split(" ")[0]
    return "T" in day or day[5:] not in ("07-01", "01-01")


def vignettes(a):
    old, france, rng = sibling("91_stopped"), sibling("74_france"), np.random.default_rng(22)
    d, _, places, _ = france.load()
    want = sorted({(p, m, t) for _, p, one, t, near in CASES for m in (one, *near)})
    other = d[(d.statut == "ok") & d.t.str.contains("SPOT.2024") & ~d.parc.isin([c[1] for c in CASES])].sample(MIX, random_state=22)
    k = pd.DataFrame(want + list(zip(other.parc, other.m, other.t, strict=True)), columns=["parc", "m", "t"]).merge(places[["parc", "m", "lon", "lat"]], on=["parc", "m"])
    k["tour"] = rng.integers(360, size=len(k))
    k = k.iloc[rng.permutation(len(k))].reset_index(drop=True)
    k.insert(0, "vignette", [f"S{i + 1:02d}" for i in range(len(k))])
    old.sheets(k, a.work, france)
    k.to_csv(OUT / "une_image_cle.csv", index=False)
    print(len(k), "vignettes")


def controle(a):
    """Après coup : chaque machine de travers sur la première image après un accident, et sa plus proche voisine lue."""
    old, france, rng = sibling("91_stopped"), sibling("74_france"), np.random.default_rng(23)
    d, _, places, _ = france.load()
    at, rows = places.set_index(["parc", "m"]), []
    for r in around(d, "accidents_eoliennes.csv") + around(d, "accidents_georisques.csv"):
        for parc, m, t in r["machines"]:
            g = d[(d.parc == parc) & (d.t == t) & (d.statut == "ok") & ~d.m.isin([q[1] for q in r["machines"] if q[0] == parc])]
            far = [np.hypot((at.lon[parc, q] - at.lon[parc, m]) * np.cos(np.radians(at.lat[parc, m])), at.lat[parc, q] - at.lat[parc, m]) for q in g.m]
            rows += [dict(commune=r["commune"], date=r["date"], role=role, parc=parc, m=q, t=t, lon=at.lon[parc, q], lat=at.lat[parc, q]) for role, q in (("de travers", m), ("voisine", int(g.m.iloc[int(np.argmin(far))])))]
    k = pd.DataFrame(rows).drop_duplicates(["parc", "m", "t"])
    k["tour"] = rng.integers(360, size=len(k))
    k = k.iloc[rng.permutation(len(k))].reset_index(drop=True)
    k.insert(0, "vignette", [f"C{i + 1:02d}" for i in range(len(k))])
    old.sheets(k, a.work, france)
    k.to_csv(OUT / "une_image_controle_cle.csv", index=False)
    print(len(k), "vignettes")


def montrer(a):
    """L'illustration : à gauche les machines de travers, à droite leurs voisines, sur la même prise de vue, nord en haut."""
    import cv2
    from PIL import Image, ImageDraw
    old, france, e = sibling("91_stopped"), sibling("74_france"), sibling("73_example")
    d, _, places, _ = france.load()
    at, lu, n, gap, top, foot = places.set_index(["parc", "m"]), d.set_index(["parc", "m", "t"]).lu, 380, 8, 78, 92
    rows = [("Beaucaire (Gard), 21 mars 2024", "213_1", "2024-03-21T10:10:31Z SPOT.2024", [(2, "n° 3, arrêtée"), (0, "n° 5, arrêtée"), (3, "n° 2, voisine"), (4, "n° 1, voisine")], 2),
            ("Framerville (Somme), 24 juin 2024", "1216_1", "2024-06-24T10:27:18Z SPOT.2024", [(14, "E15, brûlée en mars"), (12, "voisine"), (10, "voisine"), (7, "voisine")], 1),
            ("Ambon (Morbihan), 22 août 2019, deux mois après un incendie : c'est une voisine qui est de travers", "383_1", "2019-08-22 ORTHOPHOTOS2019", [(6, "intacte, de travers"), (7, "brûlée, dans l'axe"), (4, "voisine"), (3, "voisine")], 1)]
    board = Image.new("RGB", (4 * n + 3 * gap, 3 * (n + top) + foot))
    g = ImageDraw.Draw(board)
    for j, (title, parc, t, who, bad) in enumerate(rows):
        y, name = j * (n + top), old.layer(t)
        g.text((4, y + 8), title, font=e.font(24), fill=e.WHITE)
        for k, (m, label) in enumerate(who):
            x, way = k * (n + gap), float(lu[parc, m, t])
            im = Image.fromarray(cv2.cvtColor(cv2.resize(france.picture(name, *france.mercator(at.lon[parc, m], at.lat[parc, m]), 70, 480, "png" if "SAT" in name else "jpeg"), (n, n), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
            e.arrow(ImageDraw.Draw(im), n / 2, n / 2, way, 130, e.RED if k < bad else e.WHITE, 5)
            board.paste(im, (x, y + top))
            g.text((x + 4, y + 44), label, font=e.font(20), fill=e.RED if k < bad else e.WHITE)
            g.text((x + n - 6, y + 44), f"{way:.0f}°", font=e.font(20), fill=e.RED if k < bad else e.WHITE, anchor="ra")
    g.text((4, 3 * (n + top) + 8), "Flèche : où regarde l'éolienne, lu par l'outil sur l'image. Rouge : de travers. Blanc : voisines, sur la même prise de vue.\nÀ Beaucaire et à Framerville, les documents de l'État nomment ces machines, à ces dates. Ce sont des machines en panne, pas des machines mal réglées.\nÀ Ambon, aucun document ne dit pourquoi l'éolienne intacte est de travers. Images : IGN – ORTHO-SAT (SPOT 6-7) et BD ORTHO, Licence Ouverte.", font=e.font(17, False), fill=e.WHITE)
    board.save(ROOT / "docs/arretees_france.jpg", quality=90)


def examples(d):
    """Critère 41 : l'outil, l'œil à l'aveugle, et leurs voisines."""
    k = pd.read_csv(OUT / "une_image_cle.csv", dtype=dict(parc=str)).merge(pd.read_csv(OUT / "une_image_oeil.csv"), on="vignette")
    k["vu"] = (k.direction - k.tour) % 360
    eye, rows = k.set_index(["parc", "m", "t"]).vu, []
    for name, parc, m, t, near in CASES:
        tool = d[(d.parc == parc) & (d.t == t)]
        lu, vu = float(tool[tool.m == m].lu.iloc[0]), float(eye[(parc, m, t)])
        said = [float(eye[(parc, q, t)]) for q in near if np.isfinite(eye[(parc, q, t)])]
        way, _ = middle(said)
        spread = max((abs(float(diff(x, y))) for x in said for y in said), default=np.nan)
        yes = np.isfinite(vu) and len(said) >= 2 and spread < AGREE and abs(diff(vu, lu)) < EYE and abs(diff(vu, way)) > OFF
        rows.append(dict(eolienne=name, parc=parc, m=m, image=t, outil=lu, ecart_outil=round(askew(tool)[m], 1) if m in askew(tool) else None, oeil=round(vu, 1) if np.isfinite(vu) else None,
                         voisines_oeil=[round(v, 1) for v in said], ecart_oeil=round(float(diff(vu, way)), 1) if np.isfinite(vu) else None, confirmee=bool(yes)))
    return rows, against(k, d)


def against(k, d):
    """L'œil à l'aveugle contre l'outil."""
    both = k[["parc", "m", "t", "vu"]].merge(d[["parc", "m", "t", "lu"]], on=["parc", "m", "t"]).dropna()
    gap = np.abs(diff(both.vu, both.lu))
    return dict(lues=len(both), sur=len(k), ecart_median=round(float(np.median(gap)), 1), moins_de_20=int((gap < EYE).sum()), retournees=int((gap > 150).sum()))


def checked(d):
    """Après coup : les machines de travers après un accident, et leurs voisines, relues à l'aveugle."""
    k = pd.read_csv(OUT / "une_image_controle_cle.csv", dtype=dict(parc=str)).merge(pd.read_csv(OUT / "une_image_controle_oeil.csv"), on="vignette")
    k["vu"] = (k.direction - k.tour) % 360
    return {role: against(g, d) for role, g in k.groupby("role")}


def around(d, source, years=0):
    """Critère 42 : part de machines de travers sur la première image datée après l'accident, et sur la dernière avant."""
    past = sibling("82_known_accidents")
    where = pd.read_csv(OUT / "france_communes.csv", dtype=dict(parc=str, departement=str))
    where["nom"], rows = where.commune.map(past.plain), []
    for e in pd.read_csv(ROOT / "data" / source, dtype=str).itertuples():
        day, tally, when, turned = pd.Timestamp(e.date) + pd.DateOffset(years=years), dict(avant=[0, 0], apres=[0, 0]), {}, []
        for parc in where[(where.nom == past.plain(e.commune)) & (where.departement == e.departement)].parc.unique():
            seen = {}
            for t, g in d[d.parc == parc].groupby("t"):
                gap = (pd.Timestamp(t[:10]) - day).days / 30.44
                if dated(t) and gap and abs(gap) <= MONTHS and (one := askew(g)):
                    seen[gap] = one
                    when[parc, gap] = t
            before, after = max((q for q in seen if q < 0), default=None), min((q for q in seen if q > 0), default=None)
            if before is not None and after is not None:
                for side, q in (("avant", before), ("apres", after)):
                    tally[side][0] += sum(abs(v) > OFF for v in seen[q].values())
                    tally[side][1] += len(seen[q])
                turned += [(parc, m, when[parc, after]) for m, v in seen[after].items() if abs(v) > OFF]
        if tally["avant"][1]:
            rows.append(dict(date=e.date, commune=e.commune, type=e.type, avant=tally["avant"], apres=tally["apres"], machines=turned))
    return rows


def signs(rows, worth):
    """Test des signes exact, d'un seul côté : (parcs où la valeur monte, où elle baisse, probabilité)."""
    more, less = (sum(s * (float(worth(r["apres"])) - worth(r["avant"])) > 0 for r in rows) for s in (1, -1))
    return more, less, sum(math.comb(more + less, k) for k in range(more, more + less + 1)) / 2 ** (more + less)


def juger(a=None):
    d, _, _, _ = sibling("74_france").load()
    both = lambda years=0: around(d, "accidents_eoliennes.csv", years) + around(d, "accidents_georisques.csv", years)  # noqa: E731
    share = lambda q: q[0] / q[1]  # noqa: E731
    rows = both()
    more, less, p = signs(rows, share)
    named, eye = examples(d) if (OUT / "une_image_oeil.csv").exists() else ([], {})
    good = [r for r in named if r["confirmee"]]
    # Pour situer : sur toutes les images datées de France, combien de machines sont de travers ?
    every = [v for t, g in d[d.t.map(dated)].groupby(["parc", "t"]) for v in askew(g).values()] if a else []
    out = dict(exemples=named, oeil=eye, critere_41=len({r["parc"] for r in good}) >= 2, parcs_accidentes=len(rows), plus_apres=more, moins_apres=less,
               de_travers_avant=[sum(r["avant"][i] for r in rows) for i in (0, 1)], de_travers_apres=[sum(r["apres"][i] for r in rows) for i in (0, 1)],
               p=round(p, 4), critere_42="non mesuré" if len(rows) < ENOUGH else bool(p < 0.05), detail=rows)
    if a:
        out["apres_coup"] = dict(au_moins_une=signs(rows, lambda q: q[0] > 0), oeil=checked(d), dates_decalees={y: signs(both(y), share) for y in (-3, -2, 2, 3)})
        out["france"] = dict(lectures=len(every), de_travers=sum(abs(v) > OFF for v in every))
        (OUT / "une_image_bilan.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=None).replace("}, {", "},\n{"))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["vignettes", "controle", "montrer", "juger"])
    ap.add_argument("--work", type=Path, default=Path("vignettes22"))
    A = ap.parse_args()
    dict(vignettes=vignettes, controle=controle, montrer=montrer, juger=juger)[A.etape](A)
