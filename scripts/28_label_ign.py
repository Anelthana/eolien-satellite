"""Étiquette les vignettes IGN sans annotation manuelle : une étiquette n'est retenue que si deux avis concordent.

Avis 1 : la machine, lue par la paire de réseaux « machine ».
Avis 2 : son ombre, lue par la paire « ombre ». La date de prise de vue étant inconnue, la position des ombres est
         déduite de la scène (même décalage pied -> ombre pour toutes les machines d'un parc la même année).
Avis 3 : l'orientation commune des autres machines du parc dans la même image.

Niveaux :  ombre  = machine et ombre d'accord (< 20°)
           parc   = le parc désigne un sens net et la lecture est sur cet axe ; le SENS vient du parc (corrige les inversions)
           absent = aucune machine du parc visible cette année-là, ni directement ni par son ombre (négatif)
           rejet  = tout le reste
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
    d, chips, threads = args
    from eolien.engine import Engine
    e, out = Engine(threads=threads), []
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
        g = g.assign(yaw=p["yaw"], conf=p["conf"], pres=p["presence"], hub_x=p["hub"][:, 0], hub_y=p["hub"][:, 1], om_yaw=sy, om_conf=sc, om_pres=pres,
                     om_dx=s[0], om_dy=s[1], om_n=sup)
        out.append(g)
    return pd.concat(out)


def label(d):
    """Règles d'étiquetage, scène par scène."""
    out = []
    for _, g in d.groupby(["parc", "source", "annee"], sort=False):
        g = g.reset_index(drop=True)
        vis, y, lab, niv = (g.pres > 0.5).values, g.yaw.values, np.full(len(g), np.nan), np.array(["rejet"] * len(g), object)
        agree = vis & (g.om_conf > 0.5).values & (g.conf > 0.35).values & (np.abs(dang(g.om_yaw, y)) < 20)
        for i in range(len(g)):
            if not vis[i]:
                continue
            if agree[i]:
                lab[i], niv[i] = cmean([y[i], g.om_yaw[i]], [2, 1])[0], "ombre"
                continue
            # sens du parc : les autres machines, celles que l'ombre confirme comptant double
            o = vis & (np.arange(len(g)) != i) & (g.conf > 0.5).values
            if o.sum() < 3:
                continue
            m, r = cmean(y[o], g.conf[o] * np.where(agree[o], 2, 1))
            if r < 0.93 or np.mean(np.abs(dang(y[o], m)) < 25) < 0.85:
                continue
            e = abs(float(dang(y[i], m)))
            if g.conf[i] > 0.25 and (e < 20 or e > 160):
                lab[i], niv[i] = (y[i] if e < 20 else (y[i] + 180) % 360), "parc"
        if len(g) and (g.pres < 0.2).all() and (g.om_pres < 0.3).all():
            niv[:] = "absent"
        out.append(g.assign(label=lab, niveau=niv))
    return pd.concat(out, ignore_index=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--chips", required=True)
    ap.add_argument("--splits", nargs="+", default=["train", "val"])
    ap.add_argument("--limit", type=int, default=0, help="nombre maximal de scènes")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = pd.read_csv(f"{a.chips}/chips.csv")
    d = d[d.split.isin(a.splits)]
    d["s"] = d.groupby(["parc", "source", "annee"]).ngroup()
    ids = np.random.default_rng(0).permutation(d.s.unique())[:a.limit or None]
    parts = [(d[d.s.isin(q)].drop(columns="s"), a.chips, 1) for q in np.array_split(ids, max(a.jobs * 4, 1)) if len(q)]
    with mp.get_context("spawn").Pool(a.jobs) as p:
        r = pd.concat(p.imap_unordered(read, parts), ignore_index=True)
    r = label(r)
    r.to_csv(a.out, index=False, float_format="%.4f")
    print(len(r), "vignettes ;", r.niveau.value_counts().to_dict(), "; sens inversé corrigé par le parc :", int(((r.niveau == "parc") & (np.abs(dang(r.label, r.yaw)) > 90)).sum()))
