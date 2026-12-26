"""Petit réseau appris de zéro contre encodeur pré-entraîné AFFINÉ : mêmes images simulées, mêmes augmentations, même tête d'angle.

    python scripts/44_finetune_backbones.py --backbone tiny --epochs 20 --lr 2e-3 ...
    python scripts/44_finetune_backbones.py --backbone convnext_tiny.dinov3_lvd1689m --pretrained --epochs 5 --lr 1e-4 ...
"""
import argparse
import importlib.util
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from eolien.angles import summary
from eolien.data import dihedral, load_real
from eolien.infer import _bins_to_canonical
from eolien.model import YawNet

spec = importlib.util.spec_from_file_location("train", Path(__file__).with_name("04_train.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)


@torch.no_grad()
def eight(m, X, bs=64):
    """Azimut après moyenne des 8 symétries."""
    m.eval()
    P = 0
    for k in range(8):
        Xk, _ = dihedral(X, np.zeros(len(X)), k)
        P = P + _bins_to_canonical(torch.cat([m(x).float().softmax(1) for x, _ in T.batches(Xk, np.zeros(len(Xk), np.float32), bs, None, False)]), k)
    return m.head.decode((P / 8).clamp_min(1e-9).log())[0].numpy()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--chips", required=True)
    ap.add_argument("--backbone", default="tiny")
    ap.add_argument("--pretrained", action="store_true")
    ap.add_argument("--lr", type=float, required=True, help="pas de l'encodeur ; la tête d'un encodeur pré-entraîné apprend à 2e-3")
    ap.add_argument("--epochs", type=int, required=True)
    ap.add_argument("--n", type=int, default=8000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    X, y = np.load(a.train + "_x.npy", mmap_mode="r")[:a.n], np.load(a.train + "_y.npy")[:a.n]
    Xr, d = load_real(a.labels, a.chips, 0.8, 128)
    m = YawNet(a.backbone, "bins", a.pretrained).to(memory_format=torch.channels_last)
    rates = [a.lr, 2e-3 if a.pretrained else a.lr]
    opt = torch.optim.AdamW([dict(params=q.parameters(), lr=r) for q, r in zip((m.body, m.head), rates, strict=True)], weight_decay=0.02)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, rates, total_steps=len(y) // 64 * a.epochs, pct_start=0.15)
    t0 = time.time()
    for ep in range(a.epochs):
        m.train()
        for x, yb in T.batches(X, y, 64, rng, True, 1.5):
            with torch.autocast("cpu", torch.bfloat16):
                z = m(x)
            loss = m.head.loss(z.float(), yb)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sch.step()
        print(f"passage {ep + 1} perte {loss.item():.2f} [{time.time() - t0:.0f}s]", flush=True)
    train_s, yaw = time.time() - t0, eight(m, Xr)
    one = torch.from_numpy(Xr[:1].copy()).permute(0, 3, 1, 2).float()
    with torch.no_grad():
        m(one)
        t1 = time.time()
        for _ in range(50):
            m(one)
    r = dict(args=vars(a), params_M=sum(p.numel() for p in m.parameters()) / 1e6, train_s=train_s, latence_ms=(time.time() - t1) * 20, reel_8sym=summary(yaw, d.yaw.values))
    json.dump(r, open(a.out + ".json", "w"), indent=1)
    pd.DataFrame(dict(file=d.file, yaw=d.yaw, lu=yaw)).to_csv(a.out + ".csv", index=False)
    print({k: v if isinstance(v, int) else round(v, 2) for k, v in r["reel_8sym"].items()}, f"{r['latence_ms']:.1f} ms")
