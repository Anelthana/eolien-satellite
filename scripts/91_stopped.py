"""Les éoliennes arrêtées de France, vérifiées dans les dossiers de l'État (règle : docs/protocole_solutions.md, essai 20).

    python scripts/91_stopped.py tri    # sans image -> results/arretees_candidates.csv et arretees_hasard.json, une minute
    python scripts/91_stopped.py dossiers     # réseau -> results/georisques_documents.csv.gz : tous les documents publics des parcs éoliens suivis
    python scripts/91_stopped.py vignettes --work arret    # réseau -> vignettes à l'aveugle, tournées et mélangées, et leur clé
    python scripts/91_stopped.py oeil         # réponses de results/arretees_oeil.csv contre la clé -> arretees_suivies.csv : candidates confirmées et témoins
    python scripts/91_stopped.py textes --work arret       # réseau, pdftotext, pdftoppm et tesseract (français) -> le texte des documents de ces parcs
    python scripts/91_stopped.py accidents    # critère 37 -> arretees_accidents.json
    python scripts/91_stopped.py juger        # sans réseau, avec results/arretees_dossiers.csv (documents lus) -> arretees_bilan.json
    python scripts/91_stopped.py images       # réseau -> docs/france_arretee.jpg et docs/france_incendies.jpg
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
FAR, NEAR, SPREAD, TURN, SUPPORT = 30, 20, 20, 40, 0.8  # degrés ; accord du parc
LEAST, APART, SOON, OTHERS = 3, 30, 24 * 30.44, 4  # dates normales ; jours entre deux dates ; jours avant l'absence ; voisines
API, AGENT, REACH = "https://www.georisques.gouv.fr/api/v1/installations_classees?", {"User-Agent": "eolien-research/1.0"}, 5000  # rayon (m)
SITE = 150  # position officielle de la machine (m)
HALF, SIDE, COLUMNS, PER = 65, 300, 5, 20  # demi-côté montré (m), pixels, vignettes par ligne et par planche
KNOWN = {("738_1", 3), ("712_1", 3)}  # Santilly et Saint-Georges-sur-Arnon, déjà vues ; plus les 13 disparues


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def diff(a, b):
    return (np.asarray(a, float) - b + 180) % 360 - 180


class Farm:
    """Les lectures d'un parc, machines x images dans l'ordre du temps."""

    def __init__(self, g):
        self.ids, self.t = np.unique(g.m), np.unique(g.t)
        at = np.searchsorted(self.ids, g.m), np.searchsorted(self.t, g.t)
        self.lu, self.gap = np.full((2, len(self.ids), len(self.t)), np.nan)
        self.state = np.full(self.lu.shape, "", object)
        self.state[at] = g.statut.to_numpy()
        ok = (g.statut == "ok").to_numpy()
        self.lu[at] = np.where(ok, g.lu, np.nan)
        self.gap[at] = np.where(ok & (g.accord >= SUPPORT).to_numpy(), g.ecart_outil, np.nan)
        self.day = np.array([pd.Timestamp(t[:10]).toordinal() for t in self.t])
        some = g[ok & g.ecart_outil.notna()]
        farm = ((some.lu - some.ecart_outil) % 360).groupby(some.t).first()
        self.farm = farm.reindex(self.t).to_numpy()

    def shuffled(self, rng):
        """À chaque date, les lectures changent de machine au sort."""
        new = object.__new__(Farm)
        new.__dict__ = dict(self.__dict__)
        order = np.argsort(np.where(self.state == "", np.inf, rng.random(self.state.shape)), 0)
        rank = np.argsort(np.argsort(np.where(self.state == "", np.inf, np.arange(len(self.ids))[:, None] / len(self.ids)), 0, kind="stable"), 0, kind="stable")
        pick = np.take_along_axis(order, rank, 0)
        for k in ("lu", "gap", "state"):
            setattr(new, k, np.take_along_axis(getattr(self, k), pick, 0))
        return new

    def gone(self):
        """La machine est absente pendant que ses voisines déjà lues sont vues."""
        read, seen, none = self.state == "ok", np.isin(self.state, ["ok", "review"]), self.state == "no_turbine"
        known = (np.cumsum(read, 1) - read >= 1) & (seen | none)
        n, s = known.sum(0) - known, (known & seen).sum(0) - (known & seen)
        return none & known & (n >= OTHERS) & (s >= 0.8 * n)

    def found(self):
        away, gone = np.abs(self.gap) > FAR, self.gone()
        out = []
        for i in np.flatnonzero((np.abs(self.gap) < NEAR).sum(1) >= LEAST):
            k = np.flatnonzero(away[i])
            best = None
            for a in k:
                for b in k[k > a][::-1]:
                    inside = np.flatnonzero(np.isfinite(self.lu[i, a:b + 1])) + a
                    j = k[(k >= a) & (k <= b)]
                    turn = np.abs(diff(self.farm[j][:, None], self.farm[j][None])).max()
                    if self.day[b] - self.day[a] >= APART and np.ptp(diff(self.lu[i, inside], self.lu[i, a])) <= SPREAD and turn > TURN and (best is None or len(j) > best["dates"]):
                        best = dict(m=int(self.ids[i]), cas="bloquée", dates=len(j), de=self.t[a], a=self.t[b], lu_de=self.lu[i, a], lu_a=self.lu[i, b], ecart_de=self.gap[i, a], ecart_a=self.gap[i, b], virage=round(float(turn), 1))
            if best:
                out.append(best)
            for a in k:
                if a + 1 < len(self.t) and gone[i, a + 1] and self.day[a + 1] - self.day[a] < SOON:
                    out.append(dict(m=int(self.ids[i]), cas="puis absente", dates=1, de=self.t[a], a=self.t[a + 1], lu_de=self.lu[i, a], lu_a=np.nan, ecart_de=self.gap[i, a], ecart_a=np.nan, virage=np.nan))
        return out


def old():
    return KNOWN | {(p["parc"], p["machine"]) for p in json.loads((OUT / "france_disparues.json").read_text(encoding="utf-8"))["periodes"]}


def tri(a, draws=200):
    d, _, places, _ = sibling("74_france").load()
    farms, seen = {p: Farm(g) for p, g in d.groupby("parc")}, old()
    c = pd.DataFrame([dict(parc=p) | r for p, f in farms.items() for r in f.found()])
    c["deja_vue"] = [(p, m) in seen for p, m in zip(c.parc, c.m)]
    c = c.merge(places[["parc", "m", "lon", "lat"]], on=["parc", "m"])
    c.sort_values(["deja_vue", "cas", "dates", "virage"], ascending=[True, True, False, False]).to_csv(OUT / "arretees_candidates.csv", index=False)
    rng, counts = np.random.default_rng(0), []
    for _ in range(draws):
        r = [q["cas"] for f in farms.values() for q in f.shuffled(rng).found()]
        counts.append((r.count("bloquée"), r.count("puis absente")))
    n = np.array(counts)
    out = dict(machines=int(sum(len(f.ids) for f in farms.values())), tirages=draws)
    for k, name in enumerate(("bloquée", "puis absente")):
        q = c[c.cas == name]
        out[name] = dict(trouvees=len(q), nouvelles=int((~q.deja_vue).sum()), hasard=round(float(n[:, k].mean()), 1), hasard_95=[float(v) for v in np.quantile(n[:, k], (0.025, 0.975))])
    (OUT / "arretees_hasard.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))



def ask(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
                return r.read()
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(1 + 2 * k)


def installations(lon, lat):
    """Les parcs éoliens déclarés autour d'un point."""
    out, page, pages = [], 1, 1
    while page <= pages:
        q = json.loads(ask(API + urllib.parse.urlencode(dict(page=page, page_size=100, latlon=f"{lon},{lat}", rayon=REACH))))
        out += [i for i in q["data"] if i.get("eolienne")]
        page, pages = page + 1, q["total_pages"]
    return out


def dossiers(a):
    """Un document par ligne ; un parc suivi peut avoir plusieurs installations, et l'inverse."""
    t = pd.read_csv(OUT / "france_machines.csv", dtype=dict(parc=str))
    at = t[t.debout >= 5].groupby("parc")[["lon", "lat"]].median().round(5)
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(lambda q: installations(*q), at.to_numpy()))
    rows = []
    for parc, some in zip(at.index, got):
        for i in some:
            one = dict(parc=parc, aiot=i["codeAIOT"], installation=i["raisonSociale"], commune=i["commune"], etat=i["etatActivite"])
            rows += [one | dict(date=x["dateFichier"], type=x["typeFichier"], nom=x["nomFichier"], url=x["urlFichier"]) for x in i["documentsHorsInspection"]]
            rows += [one | dict(date=x["dateInspection"], type="inspection", nom=x["fichierInspection"]["nomFichier"], url=x["fichierInspection"]["urlFichier"]) for x in i["inspections"] if (x.get("fichierInspection") or {}).get("urlFichier")]
            rows += [one] if not (i["documentsHorsInspection"] or i["inspections"]) else []
    d = pd.DataFrame(rows).drop_duplicates()
    d.to_csv(OUT / "georisques_documents.csv.gz", index=False)
    print(len(at), "parcs suivis,", d.parc.nunique(), "avec une installation,", d.aiot.nunique(), "installations,", d.url.nunique(), "documents")


def layer(t):
    """Nom de la couche de l'IGN, depuis la clé d'une image."""
    name = t.split(" ", 1)[1]
    return "ORTHOIMAGERY." + ("ORTHO-SAT." if name.startswith(("SPOT", "PLEIADES")) else "") + name


def sheets(k, work, france):
    """Une vignette par ligne, tournée de « tour » degrés, sur des planches de vingt."""
    import cv2
    work.mkdir(exist_ok=True, parents=True)

    def chip(r):
        name, kept = layer(r.t), work / f"{r.vignette}.png"
        for k in range(3):
            try:
                im = cv2.imread(str(kept)) if kept.exists() else france.picture(name, *france.mercator(r.lon, r.lat), HALF * 1.45, 480, "png" if "SAT" in name else "jpeg")
                break
            except HTTPException:  # transfert coupé en route
                if k == 2:
                    raise
        if im is not None:
            cv2.imwrite(str(kept), im)
        if im is None:
            return np.zeros((SIDE, SIDE, 3), np.uint8)
        im = cv2.resize(im, (round(SIDE * 1.45),) * 2, interpolation=cv2.INTER_CUBIC)
        half = im.shape[0] / 2
        turned = cv2.warpAffine(im, cv2.getRotationMatrix2D((half, half), -r.tour, 1), im.shape[:2], flags=cv2.INTER_CUBIC)  # tournée dans le sens des aiguilles d'une montre
        cut = round(half - SIDE / 2)
        return turned[cut:cut + SIDE, cut:cut + SIDE].copy()
    with ThreadPoolExecutor(6) as ex:
        chips = list(ex.map(chip, k.itertuples()))
    for n in range(0, len(chips), PER):
        some = chips[n:n + PER] + [np.zeros((SIDE, SIDE, 3), np.uint8)] * (-len(chips[n:n + PER]) % COLUMNS)
        for j, im in enumerate(some):
            cv2.putText(im, k.vignette[n + j] if n + j < len(k) else "", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2, cv2.LINE_AA)
            cv2.rectangle(im, (0, 0), (SIDE - 1, SIDE - 1), (255, 255, 255), 1)
        cv2.imwrite(str(work / f"planche_{n // PER + 1}.jpg"), np.vstack([np.hstack(some[q:q + COLUMNS]) for q in range(0, len(some), COLUMNS)]), [cv2.IMWRITE_JPEG_QUALITY, 93])


def vignettes(a):
    """Chaque candidate et sa plus proche voisine lue aux deux dates, sinon à la première : rien n'indique laquelle est laquelle."""
    france, rng = sibling("74_france"), np.random.default_rng(20)
    d, _, places, _ = france.load()
    c = pd.read_csv(OUT / "arretees_candidates.csv").query("not deja_vue")
    rows = []
    for n, r in enumerate(c.itertuples()):
        p, g = places[places.parc == r.parc].set_index("m"), d[(d.parc == r.parc) & (d.statut == "ok")]
        days = [r.de, r.a] if r.cas == "bloquée" else [r.de]
        fit = [m for m in p.index if m != r.m and all(len(g[(g.m == m) & (g.t == t)]) for t in days)] or [m for m in p.index if m != r.m]
        far = [np.hypot((p.lon[m] - r.lon) * np.cos(np.radians(r.lat)), p.lat[m] - r.lat) for m in fit]
        for role, m in (("candidate", r.m), ("voisine", fit[int(np.argmin(far))])):
            for when, t in (("de", r.de), ("a", r.a)):
                lu = g[(g.m == m) & (g.t == t)].lu
                rows.append(dict(cas=n, parc=r.parc, m=m, role=role, quand=when, t=t, lon=p.lon[m], lat=p.lat[m], lu=lu.iloc[0] if len(lu) else np.nan, tour=int(rng.integers(360))))
    k = pd.DataFrame(rows)
    k = k.iloc[rng.permutation(len(k))].reset_index(drop=True)
    k.insert(0, "vignette", [f"V{i + 1:03d}" for i in range(len(k))])
    sheets(k, a.work, france)
    k.to_csv(a.work / "cle.csv", index=False)
    print(len(k), "vignettes")



def seen_by_eye():
    """Par candidate : la règle de l'œil est-elle tenue ? « non jugée » si une image ne se lit pas."""
    k = pd.read_csv(OUT / "arretees_cle.csv", dtype=dict(parc=str)).merge(pd.read_csv(OUT / "arretees_oeil.csv"), on="vignette")
    k["vu"] = (k.direction - k.tour) % 360
    c = pd.read_csv(OUT / "arretees_candidates.csv", dtype=dict(parc=str)).query("not deja_vue").reset_index(drop=True)
    verdicts = []
    for n, r in c.iterrows():
        q = k[k.cas == n].set_index(["role", "quand"])
        a, b, x, y = (q.loc[z] for z in (("candidate", "de"), ("candidate", "a"), ("voisine", "de"), ("voisine", "a")))
        if r.cas == "bloquée":
            if abs(diff(a.vu, b.vu)) >= 20 or abs(diff(x.vu, y.vu)) <= 30:
                verdicts.append("non")
            else:
                verdicts.append("oui" if np.isfinite([a.vu, b.vu, x.vu, y.vu]).all() else "non jugée")
        elif a.etat == "rien" or abs(diff(a.vu, a.lu)) >= 20 or (b.etat == "pales"):
            verdicts.append("non")
        else:
            verdicts.append("oui" if np.isfinite(a.vu) and b.etat != "nuage" else "non jugée")
    return c.assign(oeil=verdicts), k


def oeil(a):
    """Les candidates confirmées, et autant de témoins : une machine d'un autre parc, tirée au sort, avec la même période."""
    c, k = seen_by_eye()
    q = k[(k.role == "voisine") & (k.sur == 2) & k.lu.notna()]
    print(len(q), "voisines : écart médian outil-œil", round(float(np.median(np.abs(diff(q.lu, q.vu)))), 1))
    print(c.groupby(["cas", "oeil"]).size().to_string())
    t = pd.read_csv(OUT / "france_machines.csv", dtype=dict(parc=str))
    rng, t = np.random.default_rng(36), t[(t.debout >= 5) & ~t.parc.isin(c.parc)]
    yes = c[c.oeil == "oui"]
    w = t.groupby("parc").sample(1, random_state=36).sample(len(yes), random_state=36)
    kept = pd.concat([yes.assign(role="candidate")[["role", "cas", "parc", "m", "lon", "lat", "de", "a"]], w.assign(role="témoin", cas="", de=yes.de.to_numpy(), a=yes.a.to_numpy())[["role", "cas", "parc", "m", "lon", "lat", "de", "a"]]])
    kept = kept.iloc[rng.permutation(len(kept))].reset_index(drop=True)
    kept.insert(0, "groupe", [f"G{i + 1:02d}" for i in range(len(kept))])
    kept.to_csv(OUT / "arretees_suivies.csv", index=False)
    c.to_csv(OUT / "arretees_candidates_oeil.csv", index=False)


def run(*a):
    """Sortie d'un programme installé ; un document illisible donne un texte vide."""
    return subprocess.run([str(q) for q in a], check=False, capture_output=True, timeout=600, env=os.environ | dict(OMP_THREAD_LIMIT="1")).stdout.decode("utf-8", "replace")  # noqa: S603


def textes(a):
    """Les documents publics des parcs suivis, en texte. Un document scanné, daté d'un an au plus avant la période, est lu par reconnaissance de caractères (trente pages au plus)."""
    folder = a.work / "documents"
    folder.mkdir(exist_ok=True, parents=True)
    d, g = pd.read_csv(OUT / "georisques_documents.csv.gz", dtype=dict(parc=str)).dropna(subset="url"), pd.read_csv(OUT / "arretees_suivies.csv", dtype=dict(parc=str))
    d = d[d.parc.isin(g.parc)]
    first = pd.to_datetime(d.parc.map(g.groupby("parc").de.min()).str[:10]) - pd.Timedelta(days=365)
    recent = set(d.url[(pd.to_datetime(d.date, errors="coerce") >= first) | d.date.isna()])
    name = {u: hashlib.sha256(u.encode()).hexdigest()[:12] for u in d.url.unique()}

    def fetch(u):
        pdf, txt = folder / f"{name[u]}.pdf", folder / f"{name[u]}.txt"
        if not txt.exists():
            try:
                pdf.write_bytes(ask(u))
            except (OSError, HTTPException) as e:
                return f"{name[u]} {type(e).__name__}"
            said = run("pdftotext", "-layout", pdf, "-")
            if len(said.strip()) < 200 and u in recent:
                run("pdftoppm", "-r", 150, "-l", 30, "-gray", "-png", pdf, folder / f"{name[u]}_p")
                pages = sorted(folder.glob(f"{name[u]}_p-*.png"))
                said = "\n".join(run("tesseract", q, "-", "-l", "fra", "--psm", 6) for q in pages)
                for q in pages:
                    q.unlink()
            txt.write_text(said, encoding="utf-8")
            pdf.unlink()
        return ""
    with ThreadPoolExecutor(4) as ex:
        lost = [q for q in ex.map(fetch, name) if q]
    size = {u: len((folder / f"{n}.txt").read_text(errors="replace").strip()) for u, n in name.items() if (folder / f"{n}.txt").exists()}
    print(len(name), "documents,", len(lost), "non reçus,", sum(v < 200 for v in size.values()), "sans texte (scannés)")


def accidents(a):
    """Critère 37 : les accidents lus dans les arrêtés d'urgence (data/accidents_georisques.csv), même question qu'avec la base ARIA."""
    r = sibling("82_known_accidents").count(sibling("74_france").load()[0], "accidents_georisques.csv")
    both = [q for q in r["detail"] if q["images_apres"] and q["images_avant"]]
    out = dict(accidents=r["accidents"], dans_un_parc_suivi=r["dans_un_parc_suivi"], jugeables=len(both), vus_apres=sum(q["vu"] for q in both), vus_avant=sum(q["temoin"] for q in both), critere_37="non mesuré" if len(both) < 10 else None, detail=r["detail"])
    (OUT / "arretees_accidents.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


def exact(a, n, b, m):
    """Test exact, d'un seul côté : chance d'avoir au moins a sur n quand a + b sont répartis au sort entre n et m."""
    k = a + b
    return sum(math.comb(n, i) * math.comb(m, k - i) for i in range(a, min(n, k) + 1)) / math.comb(n + m, k)


def juger(a=None):
    """Critères 35 à 37, depuis les fichiers publiés."""
    d = pd.read_csv(OUT / "arretees_suivies.csv", dtype=dict(parc=str))[["groupe", "role", "parc", "m", "de", "a"]].merge(pd.read_csv(OUT / "arretees_dossiers.csv"), on="groupe", validate="1:1")
    place = pd.read_csv(OUT / "france_machines.csv", dtype=dict(parc=str))[["parc", "m", "lon", "lat"]]
    d = d.merge(place, on=["parc", "m"], suffixes=("_officielle", ""), validate="1:1")
    d["loin"] = np.hypot((d.lon_officielle - d.lon) * np.cos(np.radians(d.lat)), d.lat_officielle - d.lat) * 111195
    held = d[(d.role == "candidate") & (d.machine_designee == "oui") & (d.loin < SITE)]
    n, k = ({r: int(v) for r, v in q.items()} for q in (d.groupby("role").size(), d[d.appuyee == "oui"].groupby("role").size()))
    p = exact(k["candidate"], n["candidate"], k["témoin"], n["témoin"])
    seen = pd.read_csv(OUT / "arretees_candidates_oeil.csv", dtype=dict(parc=str))
    seen = seen[~seen.deja_vue]
    fire = json.loads((OUT / "arretees_accidents.json").read_text(encoding="utf-8"))
    out = dict(oeil={c: {str(o): int(v) for o, v in q.oeil.value_counts().sort_index().items()} for c, q in seen.groupby("cas")},
               etablies=[dict(parc=r.parc, m=int(r.m), distance_m=round(r.loin), de=r.de, a=r.a, document=r.document) for r in held.itertuples()], critere_35=len(held) > 0,
               suivies=n, appuyees=k, p=round(p, 3), critere_36=bool(k["candidate"] / n["candidate"] > k["témoin"] / n["témoin"] and p < 0.05),
               accidents={q: fire[q] for q in ("accidents", "dans_un_parc_suivi", "jugeables", "vus_apres", "vus_avant")}, critere_37=fire["critere_37"])
    if a:
        (OUT / "arretees_bilan.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=1))
    return out


def images(a):
    """Les illustrations de docs/solutions.md : Greneville et sa voisine ; deux éoliennes avant et après leur incendie. Images : IGN, Licence Ouverte."""
    from PIL import Image, ImageDraw
    f, e = sibling("74_france"), sibling("73_example")
    d, _, place, _ = f.load()
    place = place.set_index(["parc", "m"])
    N, GAP, TOP, FOOT = 460, 8, 46, 62

    def cell(parc, m, t, title, nacelle=None, right="", half=62):
        n = layer(t)
        im = Image.fromarray(f.picture(n, *f.mercator(*place.loc[(parc, m), ["lon", "lat"]]), half, N, "png" if "SAT" in n else "jpeg")[..., ::-1])
        if nacelle:
            lu = d[(d.parc == parc) & (d.m == m) & (d.t == t)].lu.iloc[0]
            e.arrow(ImageDraw.Draw(im), *nacelle, lu, 150, e.RED, 6)
            right = f"{lu:.0f}°"
        return im, title, right

    def board(cells, columns, foot, out):
        rows = -(-len(cells) // columns)
        im = Image.new("RGB", (columns * N + (columns - 1) * GAP, rows * (N + TOP) + FOOT))
        g = ImageDraw.Draw(im)
        for k, (c, title, right) in enumerate(cells):
            x, y = k % columns * (N + GAP), k // columns * (N + TOP)
            im.paste(c, (x, y + TOP))
            g.text((x + 4, y + 8), title, font=e.font(22), fill=e.WHITE)
            g.text((x + N - 6, y + 6), right, font=e.font(26), fill=e.RED, anchor="ra")
        g.text((4, im.height - FOOT + 6), foot, font=e.font(15, False), fill=e.WHITE)
        im.save(ROOT / "docs" / out, quality=90)

    one, two = "2024-08-22T10:25:30Z SPOT.2024", "2025-03-18T10:26:52Z SPOT.2025"
    board([cell("743_1", 7, one, "L'éolienne, 22 août 2024", (228, 139)), cell("743_1", 7, two, "18 mars 2025", (238, 152)), cell("743_1", 8, one, "Sa voisine, 22 août 2024", (230, 128)), cell("743_1", 8, two, "18 mars 2025", (232, 156))], 2,
          "Rouge : où regarde l'éolienne, lu par l'outil. La voisine a tourné, pas elle.\nImages : IGN – ORTHO-SAT (SPOT 6-7), Licence Ouverte.", "france_arretee.jpg")
    board([cell("1471_1", 4, "2024-08-24T10:08:59Z SPOT.2024", "Anoux, 24 août 2024"), cell("1471_1", 4, "2025-08-10 ORTHOPHOTOS.BDORTHO", "10 août 2025"), cell("740_1", 5, "2025-03-18T10:26:52Z SPOT.2025", "Bazoches, 18 mars 2025"), cell("740_1", 5, "2026-07-01 ORTHOPHOTOS.RVB-EXPRESS.2026", "2026")], 2,
          "Incendies officiels du 23 janvier 2025 (Anoux) et du 1er décembre 2025 (Bazoches-les-Gallerandes).\nImages : IGN – ORTHO-SAT (SPOT 6-7), BD ORTHO et ORTHO-EXPRESS, Licence Ouverte.", "france_incendies.jpg")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["tri", "dossiers", "vignettes", "oeil", "textes", "accidents", "juger", "images"])
    ap.add_argument("--work", type=Path, default=Path("arret"))
    A = ap.parse_args()
    dict(tri=tri, dossiers=dossiers, vignettes=vignettes, oeil=oeil, textes=textes, accidents=accidents, juger=juger, images=images)[A.etape](A)
