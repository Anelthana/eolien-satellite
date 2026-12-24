"""Compare des encodeurs pré-entraînés GELÉS (I-JEPA, DINOv2/v3, MAE, supervisé).

Même tête angulaire pour tous, sur la grille de jetons (jamais sur la moyenne
globale, qui efface la disposition nacelle/rotor). On mesure la précision et le
coût : paramètres, extraction par image, durée d'entraînement de la sonde.
"""
import argparse
import json
import time

import numpy as np
import timm
import torch
import torch.nn.functional as F

from eolien.angles import summary
from eolien.data import dihedral, load_real
from eolien.model import AngleHead


class Frozen(torch.nn.Module):
    def __init__(self, name, size, pretrained):
        super().__init__()
        vit = "vit" in name
        kw = dict(img_size=size, dynamic_img_size=False) if vit else {}
        self.m = timm.create_model(name, pretrained=pretrained, num_classes=0, **kw).eval()
        cfg = self.m.pretrained_cfg
        self.size, self.vit = size, vit
        self.register_buffer("mean", torch.tensor(cfg["mean"]).view(1, 3, 1, 1) * 255)
        self.register_buffer("std", torch.tensor(cfg["std"]).view(1, 3, 1, 1) * 255)

    @torch.no_grad()
    def forward(self, x):
        x = F.interpolate(x, size=self.size, mode="bicubic", align_corners=False).clamp(0, 255)
        with torch.autocast("cpu", torch.bfloat16):
            f = self.m.forward_features((x - self.mean) / self.std)
        f = f.float()
        if self.vit:
            f = f[:, self.m.num_prefix_tokens:]
            n = int(round(f.shape[1] ** 0.5))
            f = f.transpose(1, 2).reshape(len(f), -1, n, n)
        return F.adaptive_avg_pool2d(f, min(8, f.shape[-1]))


def feats(enc, X, bs=16):
    out = []
    for i in range(0, len(X), bs):
        x = torch.from_numpy(np.ascontiguousarray(X[i:i + bs][..., ::-1])).permute(0, 3, 1, 2).float()
        out.append(enc(x).half())
    return torch.cat(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--size", type=int, default=224)
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--chips", required=True)
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--n-test", type=int, default=400)
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--random", action="store_true", help="poids aléatoires : témoin")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.manual_seed(0)
    X, y = np.load(a.train + "_x.npy", mmap_mode="r")[:a.n], np.load(a.train + "_y.npy")[:a.n]
    Xt, yt = np.load(a.test + "_x.npy")[:a.n_test], np.load(a.test + "_y.npy")[:a.n_test]
    Xr, d = load_real(a.labels, a.chips, 0.8, 128)
    enc = Frozen(a.model, a.size, not a.random)
    t0 = time.time()
    Ft = feats(enc, Xt)
    ms = (time.time() - t0) / len(Xt) * 1000
    Ftr = feats(enc, X)
    R = [dihedral(Xr, d.yaw.values, k) for k in range(8)]
    Fr = [feats(enc, q[0]) for q in R]
    ext = time.time() - t0
    mu, sd = Ftr.float().mean((0, 2, 3), keepdim=True), Ftr.float().std((0, 2, 3), keepdim=True) + 1e-4
    nz = lambda f: (f.float() - mu) / sd
    head = AngleHead(Ftr.shape[1], "bins", grid=min(8, Ftr.shape[-1]))
    opt = torch.optim.AdamW(head.parameters(), 1e-3, weight_decay=0.05)
    steps, yb = a.epochs * (len(y) // 64), torch.from_numpy(np.asarray(y))
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=steps)
    t1 = time.time()
    for _ in range(a.epochs):
        for j in torch.randperm(len(yb))[: len(yb) // 64 * 64].view(-1, 64):
            loss = head.loss(head(nz(Ftr[j])), yb[j])
            opt.zero_grad()
            loss.backward()
            opt.step()
            sch.step()
    head.eval()
    with torch.no_grad():
        P = lambda f: head.decode(head(nz(f)))[0].numpy()
        h = (d.split == "holdout").values
        pr = [P(f) for f in Fr]
        real = lambda q: dict(droit=summary(pr[0][q], d.yaw.values[q]),
                              **{"8sym": summary(np.concatenate([p[q] for p in pr]), np.concatenate([r[1][q] for r in R]))})
        res = dict(model=a.model, random=a.random, size=a.size, n_train=a.n,
                   params_M=sum(p.numel() for p in enc.m.parameters()) / 1e6, latency_ms=ms,
                   extract_s=ext, train_s=time.time() - t1, synth=summary(P(Ft), yt),
                   real_holdout=real(h), real_manawatu=real(~h))
    json.dump(res, open(a.out + ".json", "w"), indent=1)
    s, r = res["synth"], res["real_holdout"]["8sym"]
    print(f"{a.model}{' (aléatoire)' if a.random else ''} {res['params_M']:.0f}M {ms:.0f} ms/im | synth med {s['med']:.1f} "
          f"flip {s['flip']:.2f} | réel med {r['med']:.1f} acc10 {r['acc10']:.2f} flip {r['flip']:.2f}")
