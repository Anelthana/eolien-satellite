"""Étiquettes d'apprentissage des prises datées (36_dated_scenes.py), sans annotation.

  lire       lit chaque machine et son ombre redressée. Écrit <out>.csv et <out>.npz
  etiqueter  trois avis : la machine, son ombre, et le vent ERA5 (5,5 m/s au moins) ou la direction du parc. Niveaux :
                deux      machine et ombre concordent (moins de 20°)
                ombre     ombre nette, d'accord avec le parc ou le vent ; la machine est mal lue
                machine   l'inverse
                parc      aucune n'est nette, mais le parc est unanime et suit le vent : direction du parc, poids réduit
                presente  machine sûre, azimut inconnu : pour le localisateur seul
                absente   ni machine ni ombre, alors que d'autres années ou les voisines en montrent une
             Tout le reste est écarté.
  empaqueter vues redressées de 224 px (<out>_ombre) et vignettes de 200 m à 1 m, au format de 29_pack_real.py (<out>_machine)
  chantiers  contre-exemples : fondations et socles que le réseau prend pour des machines, dans des scènes où aucun mât n'a d'ombre
"""
import argparse
import multiprocessing as mp
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from eolien import shadow
from eolien.engine import NB, Engine, decode_yaw
from eolien.fusion import diff, mass
from eolien.lean import common_shift
from eolien.sun import parse_time, sun


def sun_view(im, az, el, height=shadow.HEIGHT):
    c = (im.shape[0] - 1) / 2
    v = shadow.view(1.0, (c, c), az, max(el, 15), height)
    return v, v.warp(im)


def read_group(job):
    """Quelques scènes entières : lecture de production, plus l'inclinaison commune, tirée des moyeux de la vue centrée."""
    d, chips, models = job
    e, out = Engine(models, threads=1), []
    for _, q in d.groupby("scn", sort=False):
        im = [cv2.imread(f"{chips}/{f}") for f in q.file]
        n, c = len(im), (im[0].shape[0] - 1) / 2
        xy, w, _ = e.locate(im, 1.0)
        r = e.predict(im, 1.0)
        lean = common_shift((xy - c) * [1, -1], w * r["presence"][:, None])
        pos = np.array([sun(parse_time(u), x, y) for u, x, y in zip(q.utc, q.lon, q.lat, strict=True)])
        seen, found = shadow.read(e, lambda i, h: sun_view(im[i], *pos[i], h), dict.fromkeys(range(n), shadow.HEIGHT))  # noqa: B023
        blank = dict(across=0.0, height=0.0, probs=np.full(NB, 1 / NB))
        o = [found.get(i, blank) for i in range(n)]
        out.append(dict(i=q.index.values, az=pos[:, 0], el=pos[:, 1], lx=np.full(n, lean[0][0]), ly=np.full(n, lean[0][1]), pres=r["presence"],
                        hx=r["hub"][:, 0] - c, hy=c - r["hub"][:, 1], P=r["probs"].astype("f4"), opres=np.array([seen[i] for i in range(n)]),
                        ombre=np.array([i in found for i in range(n)]), ot=np.array([k["across"] for k in o]), oh=np.array([k["height"] for k in o]),
                        Q=np.stack([k["probs"] for k in o]).astype("f4")))
    return {k: np.concatenate([z[k] for z in out]) for k in out[0]}


def lire(a):
    D = pd.read_csv(a.work / "prises.csv")
    chips = a.work / "vignettes"
    D = D[D.split.isin(a.split) & np.array([(chips / f).exists() for f in D.file])].sort_values(["scn", "id"]).reset_index(drop=True)
    t, g = time.time(), D.groupby("scn", sort=False).ngroup().values
    jobs = [(q, str(chips), a.models) for _, q in D.groupby(g % min(400, g.max() + 1))]
    with mp.get_context("spawn").Pool(a.workers) as p:
        Z = p.map(read_group, jobs, chunksize=2)
    Z = {k: np.concatenate([z[k] for z in Z]) for k in Z[0]}
    o = np.argsort(Z["i"])
    D.to_csv(f"{a.out}.csv", index=False)
    np.savez_compressed(f"{a.out}.npz", **{k: v[o] for k, v in Z.items()})
    print(len(D), "vues lues en", round(time.time() - t), "s")


def load(name):
    """Tableau des lectures, et distributions de la machine et de l'ombre dans le même repère (nord vrai)."""
    D, z = pd.read_csv(f"{name}.csv"), dict(np.load(f"{name}.npz"))
    P, Q = z.pop("P").astype(float), z.pop("Q").astype(float)
    for k, v in z.items():
        D[k] = v
    for p, A in (("", P), ("o", Q)):
        y, c = decode_yaw(A)
        D[p + "yaw"], D[p + "conf"], D[p + "sens"] = y, c, mass(A, y) / np.maximum(mass(A, y) + mass(A, y + 180), 1e-9)
    return D, P, Q


def mean(deg, w=None):
    z = np.average(np.exp(1j * np.radians(np.asarray(deg, float))), weights=w)
    return float(np.degrees(np.angle(z)) % 360), float(abs(z))


def reference(q, others):
    """Direction de la scène pour une machine : celle des autres, confirmées deux fois, sinon le vent. (direction, tolérance, sûre)"""
    v, w = q.v.iloc[0], q.vent.iloc[0]
    if others.sum() >= 3:
        y = np.array([mean(p)[0] for p in zip(q.yaw.values[others], q.oyaw.values[others], strict=True)])
        m, r = mean(y)
        if r > 0.93 and np.mean(np.abs(diff(y, m)) < 25) >= 0.8:
            return m, 22, others.sum() >= 4 and r > 0.97 and v >= 4.5 and abs(diff(m, w)) < 35
    return (w, 35, False) if v >= 5.5 else (None, 0, False)


def one_label(r, ref, tol, sure):
    if r.ombre and r.oconf > 0.55 and abs(diff(r.oyaw, ref)) < tol:
        return r.oyaw, "ombre"
    if r.pres > 0.8 and r.conf > 0.6 and abs(diff(r.yaw, ref)) < tol:
        return r.yaw, "machine"
    if sure and (r.ombre and r.opres > 0.8 or r.pres > 0.95 and r.opres > 0.2):
        return ref, "parc"
    return np.nan, "presente" if r.ombre and r.opres > 0.9 and r.pres > 0.9 else "rejet"


def label(D):
    both = ((D.pres > 0.5) & D.ombre & (D.conf > 0.35) & (D.oconf > 0.35) & (np.abs(diff(D.yaw, D.oyaw)) < 20)).values
    lab, level = np.full(len(D), np.nan), np.array(["rejet"] * len(D), object)
    for g in D.groupby("scn", sort=False).indices.values():
        q = D.iloc[g]
        for k, i in enumerate(g):
            if both[i]:
                lab[i], level[i] = mean([D.yaw.values[i], D.oyaw.values[i]], [D.conf.values[i], D.oconf.values[i]])[0], "deux"
                continue
            o = both[g].copy()
            o[k] = False
            ref, tol, sure = reference(q, o)
            if ref is not None:
                lab[i], level[i] = one_label(q.iloc[k], ref, tol, sure)
    D = D.assign(label=lab, niveau=level)
    first = D[D.niveau != "rejet"].groupby("id").annee.min()  # première année où la machine est vue
    first, none, by = D.id.map(first), (D.opres < 0.08) & (D.niveau == "rejet"), D.groupby("scn")
    before = none & (D.annee < first) & (by.opres.transform("median") < 0.2) & (by.pres.transform("median") < 0.5)
    never = none & first.isna() & (by.opres.transform(lambda x: (x > 0.7).mean()) > 0.6) & (D.groupby("id").opres.transform("max") < 0.15)
    D.loc[before | never, "niveau"] = "absente"
    return D


def etiqueter(a):
    D = label(load(a.lectures)[0])
    D.to_csv(f"{a.out}.csv", index=False)
    print(D.niveau.value_counts().to_dict())
    k = D.label.notna() & (D.v >= 5.5)
    print("écart au vent, au moins 5,5 m/s :", np.abs(diff(D.label[k], D.vent[k])).groupby(D.niveau[k]).median().round(1).to_dict())


def cut(job):
    f, az, el, height = job
    cv2.setNumThreads(1)
    im = cv2.imread(f)
    o = (im.shape[0] - 200) // 2
    return sun_view(im, az, el, height)[1], im[o:o + 200, o:o + 200]


def empaqueter(a):
    rng = np.random.default_rng(0)
    E = pd.read_csv(f"{a.lectures}.csv")
    E = E[E.niveau != "rejet"].assign(chemin=lambda d: f"{a.work}/vignettes/" + d.file)
    if a.vides:  # lieux sans éolienne : soleil tiré parmi ceux des vraies prises
        C = pd.read_csv(f"{a.vides}/chips.csv")
        C = [f"{a.vides}/{f}" for f in C[C.split == "train"].file if Path(a.vides, f).exists()]
        j = rng.integers(len(E), size=len(C))
        E = pd.concat([E, pd.DataFrame(dict(chemin=C, az=E.az.values[j], el=E.el.values[j], annee=E.annee.values[j], niveau="absente", scn=[f"vide{i}" for i in range(len(C))]))], ignore_index=True)
    none, t = (E.niveau == "absente").values, np.radians(E.az.values)
    across = np.stack([-np.cos(t), np.sin(t)], 1)  # droite de la vue redressée, en (est, nord)
    foot = np.stack([E.hx - E.lx, E.hy - E.ly], 1)
    seen, read = (np.hypot(*foot.T) < 15) & (E.pres > 0.5).values, E.ombre.fillna(False).values.astype(bool)
    # moyeu de l'ombre : lu, sinon déduit de la machine et de la hauteur des voisines
    tall = E.scn.map(E[E.niveau.isin(["deux", "ombre"])].groupby("scn").oh.median()).fillna(80.0)
    side, high = np.where(read, E.ot, np.where(seen, (foot * across).sum(1), 0.0)), np.where(read, E.oh, tall)
    # vue la plus souvent centrée à 95 m, parfois plus bas ou plus haut, comme les cherche ``shadow.read``
    u, (_, low, top) = rng.random(len(E)), [shadow.HEIGHT * k for k in shadow.LOOKS]
    height = np.where(none & (u < 0.3) | read & (high < 95) & ((u < 0.2) | (high < 45)), low, shadow.HEIGHT)
    height = np.where(none & (u > 0.9) | read & (high > 90) & ((u > 0.9) | (high > 145)), top, height)
    mid, g = (shadow.SIZE - 1) / 2, shadow.GSD * np.maximum(1, height / shadow.HEIGHT)
    w = E.niveau.map(dict(deux=1.0, ombre=1.3, machine=1.3, parc=0.5, presente=0.6, absente=1.0)).values / np.sqrt(E.groupby("scn").scn.transform("size").values)
    S = pd.DataFrame(dict(file=E.chemin, scn=E.scn, niveau=E.niveau, label=(E.label - E.az - 180) % 360, hauteur_vue=height, x=mid + side / g, y=mid - (high - height) / g, w=w))
    M = pd.DataFrame(dict(file=E.chemin, parc=E.scn, annee=E.annee, gsd=1.0, niveau=np.where(none, "absent", E.niveau), label=E.label,
                          x=99.5 + np.where(seen, E.hx, E.lx + side * across[:, 0]), y=99.5 - np.where(seen, E.hy, E.ly + side * across[:, 1]), w=w))
    S.loc[(E.niveau == "machine") & (E.opres < 0.5), "w"] *= 0.5
    M.loc[E.niveau == "ombre", "w"] *= 1.5
    for q in (S, M):
        q.loc[none, ["label", "x", "y"]] = np.nan
        q.loc[none, "w"] *= 0.5 * q.w[~none].sum() / q.w[none].sum()
    S["w_hub"] = np.where(none | read, S.w, 0)
    for name, q in (("ombre", S), ("machine", M)):
        q.to_csv(f"{a.out}_{name}.csv", index=False, float_format="%.4f")
    A, B = (np.lib.format.open_memmap(f"{a.out}_{k}.npy", mode="w+", dtype=np.uint8, shape=(len(E), s, s, 3)) for k, s in (("ombre", shadow.SIZE), ("machine", 200)))
    with mp.get_context("spawn").Pool(a.workers) as p:
        for i, (v, m) in enumerate(p.imap(cut, zip(E.chemin, E.az, E.el, height, strict=True), chunksize=64)):
            A[i], B[i] = v, m
    A.flush()
    B.flush()
    print(len(E), E.niveau.value_counts().to_dict())


def chantiers(a):
    D = load(a.lectures)[0]
    by = D.groupby("scn")
    D = D[(D.pres >= 0.3) & (D.opres < 0.2) & ~by.ombre.transform("any") & (by.opres.transform("max") < 0.5)]
    if D.empty:
        raise SystemExit("aucune machine imaginaire dans ces lectures : rien à écrire")
    np.save(f"{a.out}.npy", np.stack([cv2.imread(f"{a.work}/vignettes/{f}")[100:300, 100:300] for f in D.file]))
    w = D.pres / np.sqrt(D.groupby("scn").scn.transform("size"))
    pd.DataFrame(dict(file=D.file, parc=D.scn, annee=D.annee, gsd=1.0, niveau="absent", label=np.nan, x=np.nan, y=np.nan, w=w)).to_csv(f"{a.out}.csv", index=False)
    print(len(D), "vignettes dans", D.scn.nunique(), "scènes")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "etiqueter", "empaqueter", "chantiers"])
    ap.add_argument("--work", type=Path, help="dossier de travail de 36_dated_scenes.py")
    ap.add_argument("--split", nargs="+", default=["train"])
    ap.add_argument("--models", default="src/eolien/weights")
    ap.add_argument("--lectures", help="sortie de l'étape précédente, sans extension")
    ap.add_argument("--vides", help="lieux sans éolienne : dossier et chips.csv")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    {"lire": lire, "etiqueter": etiqueter, "empaqueter": empaqueter, "chantiers": chantiers}[a.etape](a)
