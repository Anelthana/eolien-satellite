"""Entraîne un réseau sur synthétique, évalue sur synthétique tenu à l'écart et sur réel."""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from eolien.angles import summary
from eolien.data import dihedral, load_real
from eolien.model import YawNet


def degrade_gsd(x, f):
    """Simule un pas de pixel ``f`` fois plus grossier, puis revient à la taille du réseau."""
    if f <= 1.01:
        return x
    n = x.shape[-1]
    lo = F.interpolate(x, size=max(4, round(n / f)), mode="bilinear", antialias=True, align_corners=False)
    return F.interpolate(lo, size=n, mode="bicubic", align_corners=False).clamp(0, 255)


def batches(X, y, bs, rng, train, gsd_aug=1.0, aug=True):
    idx = rng.permutation(len(y)) if train else np.arange(len(y))
    for i in range(0, len(idx) - (bs - 1 if train else 0), bs):
        j = np.sort(idx[i:i + bs])
        xb, yb = np.asarray(X[j]), y[j]
        if train and aug:
            xb, yb = dihedral(xb, yb, int(rng.integers(8)))
        x = torch.from_numpy(np.ascontiguousarray(xb[..., ::-1])).permute(0, 3, 1, 2).float()
        if train and aug:  # photométrie : gain par canal, teinte, bruit
            g = torch.empty(len(j), 3, 1, 1).uniform_(0.85, 1.15) * torch.empty(len(j), 1, 1, 1).uniform_(0.7, 1.3)
            x = (x * g + torch.empty(len(j), 1, 1, 1).uniform_(-25, 25)).clamp(0, 255)
            if gsd_aug > 1 and rng.random() < 0.6:
                x = degrade_gsd(x, float(np.exp(rng.uniform(0, np.log(gsd_aug)))))
        yield x.contiguous(memory_format=torch.channels_last), torch.from_numpy(np.asarray(yb, np.float32))


@torch.no_grad()
def predict(m, X, bs=128):
    m.eval()
    out = []
    for x, _ in batches(X, np.zeros(len(X), np.float32), bs, None, False):
        with torch.autocast("cpu", torch.bfloat16):
            z = m(x)
        a, c = m.head.decode(z.float())
        out.append(torch.stack([a, c], 1))
    return torch.cat(out).numpy()


def eval_real(m, X, d):
    """Réel : image droite, puis moyenne sur les 8 symétries (supprime le biais de vent dominant)."""
    r = {"droit": summary(predict(m, X)[:, 0], d.yaw.values)}
    P, Y = [], []
    for k in range(8):
        Xk, yk = dihedral(X, d.yaw.values, k)
        P.append(predict(m, Xk)[:, 0])
        Y.append(yk)
    r["8sym"] = summary(np.concatenate(P), np.concatenate(Y))
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--chips", required=True)
    ap.add_argument("--backbone", default="tiny")
    ap.add_argument("--head", default="bins")
    ap.add_argument("--pretrained", action="store_true")
    ap.add_argument("--n", type=int, default=0, help="limite le nombre d'images d'entraînement")
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--bs", type=int, default=64)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--gsd", type=float, default=0.8)
    ap.add_argument("--px", type=int, default=128)
    ap.add_argument("--gsd-aug", type=float, default=1.0, help="facteur max de dégradation de résolution")
    ap.add_argument("--no-aug", action="store_true", help="témoin : mêmes conditions que les encodeurs gelés")
    ap.add_argument("--init", help="poids de départ (.pt)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    X, y = np.load(a.train + "_x.npy", mmap_mode="r"), np.load(a.train + "_y.npy")
    if a.n:
        X, y = X[:a.n], y[:a.n]
    Xt, yt = np.load(a.test + "_x.npy"), np.load(a.test + "_y.npy")
    Xr, d = load_real(a.labels, a.chips, a.gsd, a.px)
    m = YawNet(a.backbone, a.head, a.pretrained).to(memory_format=torch.channels_last)
    if a.init:
        m.load_state_dict(torch.load(a.init, weights_only=True))
    opt = torch.optim.AdamW(m.parameters(), a.lr, weight_decay=0.02)
    steps = len(y) // a.bs * a.epochs
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=steps, pct_start=0.15)
    t0 = time.time()
    for ep in range(a.epochs):
        m.train()
        tot = n = 0
        for x, yb in batches(X, y, a.bs, rng, True, a.gsd_aug, not a.no_aug):
            with torch.autocast("cpu", torch.bfloat16):
                z = m(x)
            loss = m.head.loss(z.float(), yb)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sch.step()
            tot += loss.item()
            n += 1
        s = summary(predict(m, Xt)[:, 0], yt)
        print(f"ep {ep + 1} perte {tot / n:.3f} synth: med {s['med']:.2f} mae {s['mae']:.1f} flip {s['flip']:.3f} "
              f"[{time.time() - t0:.0f}s]", flush=True)
    train_s = time.time() - t0
    t1 = time.time()
    predict(m, Xt[:256], 1)
    lat = (time.time() - t1) / 256 * 1000
    hold = (d.split == "holdout").values
    res = dict(args=vars(a), params_M=sum(p.numel() for p in m.parameters()) / 1e6, train_s=train_s,
               latency_ms=lat, synth=summary(predict(m, Xt)[:, 0], yt),
               real_holdout=eval_real(m, Xr[hold], d[hold]), real_manawatu=eval_real(m, Xr[~hold], d[~hold]))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(a.out + ".json", "w"), indent=1)
    torch.save(m.state_dict(), a.out + ".pt")
    for k in ("synth",):
        print(k, {q: round(v, 3) for q, v in res[k].items()})
    for k in ("real_holdout", "real_manawatu"):
        for q in res[k]:
            print(k, q, {u: round(v, 3) for u, v in res[k][q].items()})
