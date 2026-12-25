"""Entraîne la lecture de l'ombre vue depuis le soleil : ``--task hub`` (position du moyeu) ou ``--task yaw`` (azimut).

Une seule symétrie est exacte dans cette vue, le miroir gauche-droite. ``--real`` : vues réelles étiquetées par 37_label_dated.py,
mélangées à la simulation (24_make_shadow_scenes.py). Plusieurs jeux simulés : ``--train a b --share 0.6 0.4`` ; plusieurs jeux
réels : ``--real a b --real-frac 0.3 0.3``.
"""
import argparse
import json
import time

import cv2
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

from eolien.angles import summary
from eolien.model import HubNet, YawNet, autocast

ap = argparse.ArgumentParser()
ap.add_argument("--task", choices=["hub", "yaw"], required=True)
ap.add_argument("--train", nargs="+", required=True, help="préfixes des fichiers _v.npy et _y.npy")
ap.add_argument("--share", type=float, nargs="+", help="part de chaque jeu simulé (défaut : selon sa taille)")
ap.add_argument("--test", nargs="+", required=True)
ap.add_argument("--real", nargs="+", default=[], help="préfixes .npy et .csv (x, y, label, w, w_hub)")
ap.add_argument("--real-frac", type=float, nargs="+", default=[0.6], help="part de chaque jeu réel dans un lot")
ap.add_argument("--steps", type=int, default=3000)
ap.add_argument("--init")
ap.add_argument("--bs", type=int, default=64)
ap.add_argument("--lr", type=float, default=2e-3)
ap.add_argument("--threads", type=int, default=2)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", required=True)
a = ap.parse_args()
AMP = autocast()
torch.set_num_threads(a.threads)
torch.manual_seed(a.seed)
cv2.setNumThreads(1)
rng = np.random.default_rng(a.seed)
HUB, G = a.task == "hub", 0.8
S = 160 if HUB else 128
tests = {f.split("/")[-1]: (np.load(f + "_v.npy"), np.load(f + "_y.npy")) for f in a.test}
sets = []
for f in a.train:
    X, Y = np.load(f + "_v.npy", mmap_mode="r"), np.load(f + "_y.npy")
    sets.append((X, Y, np.flatnonzero(np.isfinite(Y[:, 0]) | HUB), None))
share = np.array(a.share or [len(q[2]) for q in sets], float)
share = share / share.sum()
if a.real:
    share = np.r_[share * (1 - sum(a.real_frac)), a.real_frac]
for f in a.real:
    k = pd.read_csv(f + ".csv")
    weight = k.w_hub if HUB else k.w  # une position déduite, et non lue, ne sert qu'à centrer la lecture de l'azimut
    j = np.flatnonzero((k.label.notna() | HUB) & (weight > 0))
    w = weight.values[j]
    # colonne x vide : pas d'ombre. Azimut inconnu mais position sûre : utile au localisateur seulement.
    sets.append((np.load(f + ".npy", mmap_mode="r"), np.c_[k.label.fillna(0), k.x, k.y].astype(np.float32), j, w / w.sum()))


def cut(im, yaw, xy, train):
    """Fenêtre centrée au milieu de la vue (hub) ou sur le moyeu (yaw), avec des aléas de position, d'échelle et de soleil."""
    c = np.full(2, (im.shape[0] - 1) / 2) if HUB or not np.isfinite(xy[0]) else np.asarray(xy, float)
    r, s, d = 0.0, np.ones(2), np.zeros(2)
    if train:
        r, s = rng.normal(0, 1.5), np.exp(rng.normal(0, 0.06, 2)) * np.exp(rng.normal(0, 0.05))
        d = rng.normal(0, (5 if HUB else 1.8) * (3 if rng.random() < 0.3 else 1), 2)
    q = np.radians(r)
    A = np.array([[np.cos(q), -np.sin(q)], [np.sin(q), np.cos(q)]]) * s
    M = np.c_[A, (S - 1) / 2 + d - A @ c].astype(np.float32)
    out = cv2.warpAffine(im, M, (S, S), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return out, (yaw + r) % 360, A @ xy + M[:, 2]


def batch(n):
    x, yaw, xy = np.empty((n, S, S, 3), np.uint8), np.empty(n, np.float32), np.empty((n, 2), np.float32)
    for i, k in enumerate(rng.choice(len(sets), n, p=share)):
        A, L, idx, w = sets[k]
        j = rng.choice(idx, p=w)
        x[i], yaw[i], xy[i] = cut(np.asarray(A[j]), L[j, 0], L[j, 1:], True)
        if rng.random() < 0.5:
            x[i], yaw[i], xy[i, 0] = x[i, :, ::-1].copy(), -yaw[i] % 360, S - 1 - xy[i, 0]
    return x, yaw, xy


def tensor(x, train):
    x = torch.from_numpy(np.ascontiguousarray(x[..., ::-1])).permute(0, 3, 1, 2).float()
    if train:
        b = len(x)
        x = x * torch.empty(b, 3, 1, 1).uniform_(0.87, 1.13) * torch.empty(b, 1, 1, 1).uniform_(0.72, 1.28)
        x = (x + torch.empty(b, 1, 1, 1).uniform_(-22, 22)).clamp(0, 255)
        if rng.random() < 0.25:
            m = max(8, round(S / rng.uniform(1.2, 2.2)))
            x = F.interpolate(F.interpolate(x, size=m, mode="bilinear", antialias=True), size=S, mode="bicubic").clamp(0, 255)
    return x.contiguous(memory_format=torch.channels_last)


def frozen(Xt, Yt):
    V = [cut(im, y[0], y[1:], False) for im, y in zip(Xt, Yt, strict=True) if HUB or np.isfinite(y[0])]
    return np.stack([v[0] for v in V]), np.array([v[1] for v in V]), np.stack([v[2] for v in V])


tests = {k: frozen(*v) for k, v in tests.items()}


@torch.no_grad()
def score(Xv, yv, hv):
    Z = []
    for i in range(0, len(Xv), 128):
        with AMP:
            Z.append(m(tensor(Xv[i:i + 128], False)).float())
    Z = torch.cat(Z)
    if not HUB:
        s = summary(m.head.decode(Z)[0].numpy(), yv)
        return {k: round(float(s[k]), 3) for k in ("med", "mae", "acc10", "flip")}
    xy, p = m.decode(Z)
    ok = np.isfinite(hv[:, 0])
    e = np.hypot(*(xy.numpy() - hv).T)[ok] * G
    return dict(med_m=round(float(np.median(e)), 2), under_5m=round(float((e < 5).mean()), 3), recall=round(float((p.numpy()[ok] > 0.5).mean()), 3),
                false_pos=round(float((p.numpy()[~ok] > 0.5).mean()), 3))


def evaluate():
    m.eval()
    r = {k: score(*v) for k, v in tests.items()}
    m.train()
    return r


m = (HubNet() if HUB else YawNet()).to(memory_format=torch.channels_last)
if a.init:
    m.load_state_dict(torch.load(a.init, weights_only=True))
opt = torch.optim.AdamW(m.parameters(), a.lr, weight_decay=0.03)
sch = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.steps, pct_start=0.12)
m.train()
t0, tot, every = time.time(), 0.0, max(1, a.steps // 8)
for it in range(a.steps):
    x, yaw, xy = batch(a.bs)
    with AMP:
        z = m(tensor(x, True))
    loss = m.loss(z.float(), torch.from_numpy(xy)) if HUB else m.head.loss(z.float(), torch.from_numpy(yaw))
    opt.zero_grad(set_to_none=True)
    loss.backward()
    opt.step()
    sch.step()
    tot += loss.item()
    if (it + 1) % every == 0 or it + 1 == a.steps:
        print(f"pas {it + 1}/{a.steps} perte {tot / every:.3f} {evaluate()} [{time.time() - t0:.0f}s]", flush=True)
        tot = 0.0
torch.save(m.state_dict(), a.out + ".pt")
json.dump(dict(args=vars(a), train_s=time.time() - t0, synth=evaluate()), open(a.out + ".json", "w"), indent=1)
