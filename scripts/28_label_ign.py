"""Étiquette les vignettes IGN sans annotation manuelle : une étiquette n'est retenue que si deux avis concordent.

Avis 1 : la machine, lue par la paire de réseaux « machine ».
Avis 2 : son ombre, lue par la paire « ombre ». La date de prise de vue étant inconnue, la position des ombres est
         déduite de la scène (même décalage pied -> ombre pour toutes les machines d'un parc la même année).
Avis 3 : l'orientation commune des autres machines du parc dans la même image.

Niveaux :  ombre  = machine et ombre d'accord (< 20°)
           parc   = machine nette et parc d'accord (< 20°), ombre illisible
           corrige = la machine est mal lue, mais son ombre ET le parc concordent : l'angle vient d'eux
           manque = machine non détectée, mais ombre nette au bon endroit et d'accord avec le parc ; moyeu déduit de la scène
           hub    = machine sûrement présente (azimut inconnu) : sert au localisateur seul
           absent = parc pas encore construit cette année-là (négatif)
           rejet  = tout le reste

Deux temps : ``lire`` (long, écrit les lectures brutes) puis ``etiqueter`` (immédiat, toutes sources ensemble).
"""
import argparse
import multiprocessing as mp
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

SHADOW_CENTRES = [(335, 55), (335, 120)]  # (direction, distance en m) : passage vers 10 h 45 solaire, hémisphère nord


def dang(a, b):
    return (np.asarray(a) - b + 180) % 360 - 180


def cmean(a, w=None):
    z = np.average(np.exp(1j * np.radians(a)), weights=w)
    return float(np.degrees(np.angle(z)) % 360), float(abs(z))


def read(args):
    """Lectures brutes d'un groupe de scènes entières."""
    d, chips, threads, models = args
    from eolien.engine import MODELS, Engine
    e, out = Engine(models or MODELS, threads=threads), []
    for _, g in d.groupby(["parc", "source", "annee"], sort=False):
        g = g.reset_index(drop=True)
        im = [cv2.imread(str(Path(chips) / f)) for f in g.file]
        n, gsd = len(g), float(g.gsd[0])
        c = (im[0].shape[0] - 1) / 2
        p = e.predict(im, gsd)
        # ombres : pics candidats, en mètres depuis le pied (x est, y nord)
        pk, pw = [], []
        pres = np.zeros(n)
        for az, r in SHADOW_CENTRES:
            o = np.array([np.sin(np.radians(az)), -np.cos(np.radians(az))]) * r / gsd
            xy, w, q = e.locate(im, gsd, [(c + o[0], c + o[1])] * n, kind="shadow_")
            pk.append((xy - c) * gsd * [1, -1])
            pw.append(w * q[:, None])
            pres = np.maximum(pres, q)
        pk, pw = np.concatenate(pk, 1), np.concatenate(pw, 1)
        # décalage commun à la scène : l'amas le plus dense de candidats plausibles
        r, az = np.hypot(pk[..., 0], pk[..., 1]), np.degrees(np.arctan2(pk[..., 0], pk[..., 1])) % 360
        pw = np.where((r > 10) & (r < 200) & (np.abs(dang(az, 335)) < 50), pw, 0)
        F, W = pk.reshape(-1, 2), pw.ravel()
        near = np.hypot(F[:, None, 0] - F[None, :, 0], F[:, None, 1] - F[None, :, 1]) < 12
        k = int((near * W).sum(1).argmax())
        s = np.average(F[near[k]], axis=0, weights=W[near[k]] + 1e-9)
        dist = np.hypot(pk[..., 0] - s[0], pk[..., 1] - s[1])
        v = np.where(dist < 15, pw, 0)
        j = v.argmax(1)
        ok = v[np.arange(n), j] > 0.05
        sup = int(ok.sum())
        hub_s = pk[np.arange(n), j] * [1, -1] / gsd + c
        sy, sc = np.full(n, np.nan), np.zeros(n)
        if ok.any():
            from eolien.engine import decode_yaw
            i = np.flatnonzero(ok)
            sy[i], sc[i] = decode_yaw(e.read_yaw([im[a] for a in i], gsd, hub_s[i], "shadow_"))
        g = g.assign(yaw=p["yaw"], conf=p["conf"], pres=p["presence"], hub_x=p["hub"][:, 0], hub_y=p["hub"][:, 1], om_yaw=sy, om_conf=sc, om_pres=pres, om_x=hub_s[:, 0], om_y=hub_s[:, 1],
                     om_dx=s[0], om_dy=s[1], om_n=sup)
        out.append(g)
    return pd.concat(out)


def label(d):
    """Règles d'étiquetage, scène par scène, puis d'une année à l'autre pour les absences."""
    out = []
    for _, g in d.groupby(["parc", "source", "annee"], sort=False):
        g = g.reset_index(drop=True)
        n, y, oy, pres, conf, oc = len(g), g.yaw.values, g.om_yaw.values, g.pres.values, g.conf.values, g.om_conf.values
        lab, niv = np.full(n, np.nan), np.array(["rejet"] * n, object)
        agree = (pres > 0.5) & (oc > 0.5) & (conf > 0.35) & (np.abs(dang(oy, y)) < 20)
        if np.mean(pres < 0.2) > 0.5 or agree.sum() < 2:  # scène presque vide, ou position des ombres confirmée par une seule machine
            agree[:] = False
        for i in range(n):
            if agree[i]:
                lab[i], niv[i] = cmean([y[i], oy[i]], [2, 1])[0], "ombre"
                continue
            o = agree & (np.arange(n) != i)  # seules votent les machines que leur ombre confirme
            if pres[i] > 0.95 and conf[i] > 0.7 and oc[i] < 0.3 and o.any():
                niv[i] = "hub"
            if 0.5 <= pres[i] < 0.8:
                continue
            if o.sum() < 3:
                continue
            m, r = cmean(np.where(o, y, 0)[o])
            if r < 0.93 or np.mean(np.abs(dang(y[o], m)) < 25) < 0.85:
                continue
            if pres[i] < 0.5:
                if oc[i] > 0.7 and abs(dang(oy[i], m)) < 25:
                    lab[i], niv[i] = cmean([oy[i], m], [2, 1])[0], "manque"
                continue
            shade = oc[i] > 0.4 and abs(dang(oy[i], m)) < 25
            if conf[i] > 0.5 and abs(dang(y[i], m)) < 20:
                lab[i], niv[i] = y[i], "parc"
            elif shade:
                lab[i], niv[i] = cmean([oy[i], m], [2, 1])[0], "corrige"
        # moyeu au mauvais endroit : le décalage pied -> moyeu est commun à toute la scène (même angle de visée)
        if agree.sum() >= 3:
            h = g[["hub_x", "hub_y"]].values * g.gsd.values[:, None]
            mid = np.median(h[agree], axis=0)
            niv[(np.hypot(*(h - mid).T) > 18) & ~np.isin(niv, ["ombre", "manque"])] = "rejet"
            g.loc[niv == "manque", ["hub_x", "hub_y"]] = mid / g.gsd[0]
            lab[niv == "rejet"] = np.nan
        out.append(g.assign(label=lab, niveau=niv, n=n))
    d = pd.concat(out, ignore_index=True)
    # absences : aucune machine reconnue dans la scène, et le parc bien reconnu par la même source une année suivante
    sc = d.groupby(["parc", "source", "annee"]).agg(med=("pres", "median"), top=("pres", "max"), sur=("niveau", lambda v: v.isin(["ombre", "parc", "corrige", "manque"]).mean()))
    absent = set()
    for (p, s), g in sc.groupby(level=[0, 1]):
        g = g.droplevel([0, 1])
        seen = g.index[(g.med > 0.8) & (g.sur > 0.4)]
        if len(seen):
            absent |= {(p, s, a) for a in g.index[(g.med < 0.1) & (g.top < 0.5) & (g.sur == 0)] if a < seen.min()}
    k = [(p, s, a) in absent for p, s, a in zip(d.parc, d.source, d.annee, strict=True)]
    d.loc[k, "niveau"] = "absent"
    return d


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["lire", "etiqueter"])
    ap.add_argument("--chips", help="lire : dossier des vignettes")
    ap.add_argument("--splits", nargs="+", default=["train", "val"])
    ap.add_argument("--par-scene", type=int, default=12, help="lire : nombre maximal de machines par scène")
    ap.add_argument("--models", help="lire : dossier des réseaux (défaut : ceux du paquet)")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--brut", nargs="+", help="etiqueter : fichiers produits par lire")
    ap.add_argument("--out", required=True, help="lire : CSV brut ; etiqueter : préfixe, un CSV par source")
    a = ap.parse_args()
    if a.etape == "lire":
        d = pd.read_csv(f"{a.chips}/chips.csv")
        d = d[d.split.isin(a.splits)].sample(frac=1, random_state=0).groupby(["parc", "source", "annee"]).head(a.par_scene)
        d["s"] = d.groupby(["parc", "source", "annee"]).ngroup()
        ids = np.random.default_rng(0).permutation(d.s.unique())
        parts = [(d[d.s.isin(q)].drop(columns="s"), a.chips, 1, a.models) for q in np.array_split(ids, a.jobs * 8) if len(q)]
        with mp.get_context("spawn").Pool(a.jobs) as p:
            r = pd.concat(p.imap_unordered(read, parts), ignore_index=True)
        r.to_csv(a.out, index=False, float_format="%.4f")
        print(len(r), "vignettes lues")
    else:
        d = label(pd.concat([pd.read_csv(f) for f in a.brut], ignore_index=True))
        for s, g in d.groupby("source"):
            g.to_csv(f"{a.out}_{s}.csv", index=False, float_format="%.4f")
            print(s, pd.crosstab(g.niveau, g.split).to_string(), sep="\n")
