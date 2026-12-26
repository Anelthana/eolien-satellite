"""Entraîne l'un des deux étages : ``--task hub`` (localisateur) ou ``--task yaw`` (lecture fine).

Phase 1 sur simulation ; phase 2 (``--real-steps``) avec une part ``--real-frac`` de vignettes réelles par lot :
aériennes annotées (``--labels``, ``--chips``) ou satellite étiquetées automatiquement (``--pack``, voir 29_pack_real.py).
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
ap.add_argument("--train", required=True)
ap.add_argument("--test", required=True)
ap.add_argument("--labels")
ap.add_argument("--chips")
ap.add_argument("--pack", nargs="+", help="préfixes complets des tableaux de 29_pack_real.py, tirés à parts égales")
ap.add_argument("--real-frac", type=float, default=0.25)
ap.add_argument("--aerial-frac", type=float, default=0.0, help="avec --pack : part du lot prise en plus dans --labels/--chips")
ap.add_argument("--n", type=int, default=0)
ap.add_argument("--epochs", type=int, default=8)
ap.add_argument("--real-steps", type=int, default=0)
ap.add_argument("--init")
ap.add_argument("--resume-step", type=int, default=0, help="reprend un apprentissage interrompu : --init donne ses poids, ce nombre les pas déjà faits")
ap.add_argument("--invert-init", action="store_true", help="départ équivalent au réseau --init appliqué à l'image en négatif (ombre)")
ap.add_argument("--bs", type=int, default=64)
ap.add_argument("--lr", type=float, default=2e-3)
ap.add_argument("--backbone", default="tiny", help="étage « yaw » : encodeur timm pré-entraîné, affiné à --lr ; sa tête apprend à 2e-3")
ap.add_argument("--gsd-aug", type=float, default=4.0)
ap.add_argument("--threads", type=int, default=4)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", required=True)
a = ap.parse_args()
AMP = autocast()
torch.set_num_threads(a.threads)
torch.manual_seed(a.seed + a.resume_step)
cv2.setNumThreads(1)
rng = np.random.default_rng(a.seed + a.resume_step)
HUB = a.task == "hub"
S, GSD = (160, 0.8) if HUB else (128, 0.4)
X, Y = np.load(a.train + ("_c.npy" if HUB else "_f.npy"), mmap_mode="r"), np.load(a.train + "_y.npy")
Xt, Yt = np.load(a.test + ("_c.npy" if HUB else "_f.npy")), np.load(a.test + "_y.npy")
pool = np.arange(a.n or len(Y))
if not HUB:
    pool, k = pool[~np.isnan(Y[pool, 0])], ~np.isnan(Yt[:, 0])
    Xt, Yt = Xt[k][:, 24:152, 24:152], Yt[k]
R = K = None
if a.pack:
    K = []
    for q in a.pack:
        k = pd.read_csv(q + ".csv")
        j = np.flatnonzero(k.label.notna() | HUB)
        w = k.w.values[j] * (np.where(k.niveau.values[j] == "absent", 0.5, 1) if HUB else 1)
        K.append((np.load(q + ".npy", mmap_mode="r"), k, j, w / w.sum()))
if a.real_steps and (a.aerial_frac or not a.pack):
    d = pd.read_csv(a.labels)
    d = d[(d.status == "ok") | (HUB & (d.status != "ambiguous"))].reset_index(drop=True)
    R = [cv2.imread(f"{a.chips}/{f}") for f in d.file]


def sym(x, yaw, xy, k, n):
    """Symétrie n° k sur le lot (exacte), pour l'image, l'azimut et la position."""
    x = np.rot90(x, k % 4, axes=(1, 2))
    u, v = xy[:, 0].copy(), xy[:, 1].copy()
    for _ in range(k % 4):
        u, v = v, n - 1 - u
    yaw = yaw - 90 * (k % 4)
    if k >= 4:
        x, yaw, u = x[:, :, ::-1], -yaw, n - 1 - u
    return x, yaw % 360, np.stack([u, v], 1)


def synth(n):
    j = np.sort(rng.choice(pool, n, replace=False))
    x, y = np.asarray(X[j]), Y[j]
    if not HUB:  # erreur de centrage du localisateur : sigma 1,6 m, et 4,8 m dans 30 % des cas
        o = np.clip(np.round(24 + rng.normal(0, 4, (n, 2)) * np.where(rng.random((n, 1)) < 0.3, 3, 1)), 0, 48).astype(int)
        x = np.stack([q[v:v + S, u:u + S] for q, (u, v) in zip(x, o)])
    return x, y[:, 0], y[:, 1:]


def real(n):
    x, yaw, xy = np.empty((n, S, S, 3), np.uint8), np.empty(n, np.float32), np.empty((n, 2), np.float32)
    for i in range(n):
        j = rng.integers(len(R))
        ok, r, s = d.status[j] == "ok", rng.uniform(0, 360), 0.25 / GSD * rng.uniform(0.85, 1.18)
        h = np.array([d.nose_x[j], d.nose_y[j]]) if ok else np.array([320.0, 320.0])
        c = np.array([320.0, 320.0]) if HUB else h
        M = cv2.getRotationMatrix2D(tuple(c), -r, s)
        M[:, 2] += S / 2 - 0.5 - c + rng.normal(0, 1.6 / GSD * (2 if HUB or rng.random() < 0.3 else 1), 2)
        im = cv2.GaussianBlur(R[j], (0, 0), 0.4 / s)
        x[i] = cv2.warpAffine(im, M, (S, S), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        yaw[i], xy[i] = ((d.yaw[j] + r) % 360, M[:, :2] @ h + M[:, 2]) if ok else (np.nan, np.nan)
    return x, yaw, xy


def packed(n):
    """Vignettes satellite réelles : rotation, échelle et centrage tirés au hasard."""
    x, yaw, xy = np.empty((n, S, S, 3), np.uint8), np.empty(n, np.float32), np.empty((n, 2), np.float32)
    for i in range(n):
        A, k, idx, w = K[rng.integers(len(K))]
        j = rng.choice(idx, p=w)
        g, seen = k.gsd[j], k.niveau[j] != "absent"
        r, s, mid = rng.uniform(0, 360), g / GSD * rng.uniform(0.85, 1.18), (A.shape[1] - 1) / 2
        h = np.array([k.x[j], k.y[j]]) if seen else np.array([mid, mid])
        c = np.array([mid, mid]) if HUB else h
        M = cv2.getRotationMatrix2D(tuple(c), -r, s)
        far = rng.random() < 0.3  # position fausse d'une douzaine de mètres (localisateur), ou localisation imprécise (lecture)
        M[:, 2] += S / 2 - 0.5 - c + rng.normal(0, 1.6 / GSD * (2.5 if HUB or far else 1) * (3 if HUB and far else 1), 2)
        im = np.asarray(A[j])
        if s < 0.9:
            im = cv2.GaussianBlur(im, (0, 0), 0.4 / s)
        x[i] = cv2.warpAffine(im, M, (S, S), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        # pour le localisateur, seule compte la position : l'azimut peut être inconnu
        yaw[i], xy[i] = ((np.nan_to_num(k.label[j]) + r) % 360, M[:, :2] @ h + M[:, 2]) if seen else (np.nan, np.nan)
    return x, yaw, xy


def tensor(x, train):
    x = torch.from_numpy(np.ascontiguousarray(x[..., ::-1])).permute(0, 3, 1, 2).float()
    if train:
        b = len(x)
        x = x * torch.empty(b, 3, 1, 1).uniform_(0.87, 1.13) * torch.empty(b, 1, 1, 1).uniform_(0.72, 1.28)
        x = (x + torch.empty(b, 1, 1, 1).uniform_(-22, 22)).clamp(0, 255)
        if a.gsd_aug > 1 and rng.random() < 0.55:  # image source plus grossière
            m = max(8, round(S / np.exp(rng.uniform(0, np.log(a.gsd_aug / (2 if HUB else 1))))))
            x = F.interpolate(F.interpolate(x, size=m, mode="bilinear", antialias=True), size=S, mode="bicubic").clamp(0, 255)
    return x.contiguous(memory_format=torch.channels_last)


@torch.no_grad()
def evaluate():
    m.eval()
    Z = []
    for i in range(0, len(Xt), 128):
        with AMP:
            Z.append(m(tensor(Xt[i:i + 128], False)).float())
    Z = torch.cat(Z)
    m.train()
    if not HUB:
        s = summary(m.head.decode(Z)[0].numpy(), Yt[:, 0])
        return {k: round(float(s[k]), 3) for k in ("med", "mae", "acc10", "flip")}
    xy, p = m.decode(Z)
    ok = ~np.isnan(Yt[:, 0])
    e = np.hypot(*(xy.numpy() - Yt[:, 1:]).T)[ok] * GSD
    return dict(med_m=round(float(np.median(e)), 2), under_3m=round(float((e < 3).mean()), 3), under_5m=round(float((e < 5).mean()), 3),
                recall=round(float((p.numpy()[ok] > 0.5).mean()), 3), false_pos=round(float((p.numpy()[~ok] > 0.5).mean()), 3))


BIG = a.backbone != "tiny"
m = (HubNet() if HUB else YawNet(a.backbone, pretrained=BIG and not a.init)).to(memory_format=torch.channels_last)
if a.init:
    s0 = torch.load(a.init, weights_only=True)
    if a.invert_init:
        k = "enc.0.0.0.weight" if HUB else "body.net.0.weight"
        s0[k], s0["mean"] = -s0[k], 255 - s0["mean"]
    m.load_state_dict(s0)
rates = [a.lr, 2e-3] if BIG else [a.lr]
groups = [dict(params=q.parameters(), lr=r) for q, r in zip([m.body, m.head] if BIG else [m], rates, strict=True)]
opt = torch.optim.AdamW(groups, weight_decay=0.03)
per = len(pool) // a.bs
steps = a.real_steps or per * a.epochs
sch = torch.optim.lr_scheduler.OneCycleLR(opt, rates, total_steps=steps, pct_start=0.12)
for _ in range(a.resume_step):  # la cadence d'apprentissage reprend où elle en était ; les moyennes d'AdamW repartent de zéro
    sch.step()
m.train()
t0, tot = time.time(), 0.0
for it in range(a.resume_step, steps):
    nr = round(a.bs * a.real_frac) if R or K else 0
    na = round(a.bs * a.aerial_frac) if R and K else 0
    parts = [synth(a.bs - nr - na)] + ([(packed if K else real)(nr)] if nr else []) + ([real(na)] if na else [])
    x, yaw, xy = (np.concatenate(q) for q in zip(*parts))
    x, yaw, xy = sym(x, yaw, xy, int(rng.integers(8)), S)
    with AMP:
        z = m(tensor(x, True))
    loss = m.loss(z.float(), torch.from_numpy(xy.astype(np.float32))) if HUB else m.head.loss(z.float(), torch.from_numpy(yaw.astype(np.float32)))
    opt.zero_grad(set_to_none=True)
    loss.backward()
    opt.step()
    sch.step()
    tot += loss.item()
    if (it + 1) % (steps // min(steps, a.epochs)) == 0 or it + 1 == steps:
        print(f"pas {it + 1}/{steps} perte {tot / (steps // a.epochs):.3f} {evaluate()} [{time.time() - t0:.0f}s]", flush=True)
        tot = 0.0
        torch.save(m.state_dict(), a.out + ".pt")  # un apprentissage long peut être interrompu
torch.save(m.state_dict(), a.out + ".pt")
json.dump(dict(args=vars(a), params_M=sum(p.numel() for p in m.parameters()) / 1e6, train_s=time.time() - t0, synth=evaluate()),
          open(a.out + ".json", "w"), indent=1)
