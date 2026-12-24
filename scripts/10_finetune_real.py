"""Affine un modèle synthétique avec quelques dizaines de vignettes réelles annotées.

Chaque lot mélange synthétique (3/4) et réel (1/4). Les vignettes réelles sont
tournées d'un angle continu quelconque : 91 images couvrent ainsi tout le cercle.
"""
import argparse
import time

import cv2
import numpy as np
import pandas as pd
import torch

from eolien.data import dihedral
from eolien.model import YawNet

ap = argparse.ArgumentParser()
ap.add_argument("--init", required=True)
ap.add_argument("--train", required=True)
ap.add_argument("--labels", required=True)
ap.add_argument("--chips", required=True)
ap.add_argument("--steps", type=int, default=500)
ap.add_argument("--lr", type=float, default=4e-4)
ap.add_argument("--exclude-split", help="pour mesurer la généralisation à une région non annotée")
ap.add_argument("--threads", type=int, default=4)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", required=True)
a = ap.parse_args()
torch.set_num_threads(a.threads)
torch.manual_seed(a.seed)
cv2.setNumThreads(1)
rng = np.random.default_rng(a.seed)
d = pd.read_csv(a.labels)
d = d[d.status == "ok"]
if a.exclude_split:
    d = d[d.split != a.exclude_split]
I, Y = [cv2.GaussianBlur(cv2.imread(f"{a.chips}/{f}"), (0, 0), 1.2) for f in d.file], d.yaw.values
Xs, ys = np.load(a.train + "_x.npy", mmap_mode="r"), np.load(a.train + "_y.npy")


def real(n, px=128, gsd=0.8, src=0.25):
    out, yo = np.empty((n, px, px, 3), np.uint8), np.empty(n, np.float32)
    for i in range(n):
        j, r = rng.integers(len(I)), rng.uniform(0, 360)
        s = src / gsd * rng.uniform(0.85, 1.18)
        M = cv2.getRotationMatrix2D((320, 320), -r, s)  # rotation horaire de r
        M[:, 2] += px / 2 - 320 + rng.normal(0, 4, 2)
        im = cv2.warpAffine(I[j], M, (px, px), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        y = (Y[j] + r) % 360
        if rng.random() < 0.5:
            im, y = im[:, ::-1], (-y) % 360
        out[i], yo[i] = im, y
    return out, yo


m = YawNet().to(memory_format=torch.channels_last)
m.load_state_dict(torch.load(a.init, weights_only=True))
opt = torch.optim.AdamW(m.parameters(), a.lr, weight_decay=0.05)
sch = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.steps, pct_start=0.1)
m.train()
t0 = time.time()
for k in range(a.steps):
    j = np.sort(rng.choice(len(ys), 48, replace=False))
    xs, y1 = dihedral(np.asarray(Xs[j]), ys[j], int(rng.integers(8)))
    xr, y2 = real(16)
    x = torch.from_numpy(np.concatenate([xs, xr])[..., ::-1].copy()).permute(0, 3, 1, 2).float()
    g = torch.empty(64, 3, 1, 1).uniform_(0.88, 1.12) * torch.empty(64, 1, 1, 1).uniform_(0.75, 1.25)
    x = (x * g + torch.empty(64, 1, 1, 1).uniform_(-20, 20)).clamp(0, 255).contiguous(memory_format=torch.channels_last)
    y = torch.from_numpy(np.concatenate([y1, y2]).astype(np.float32))
    with torch.autocast("cpu", torch.bfloat16):
        z = m(x)
    loss = m.head.loss(z.float(), y)
    opt.zero_grad(set_to_none=True)
    loss.backward()
    opt.step()
    sch.step()
torch.save(m.state_dict(), a.out + ".pt")
print(f"{len(I)} vignettes réelles, {a.steps} pas, {time.time() - t0:.0f}s, perte finale {loss.item():.2f} -> {a.out}.pt")
