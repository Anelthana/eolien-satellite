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
from eolien.infer import _bins_to_canonical
from eolien.model import AngleHead


class Frozen(torch.nn.Module):
    def __init__(self, name, size, pretrained, file=None):
        super().__init__()
        vit = "vit" in name
        kw = dict(img_size=size, dynamic_img_size=False) if vit else {}
        if file:  # poids officiels Meta/torchvision téléchargés à part
            sd = torch.load(file, map_location="cpu", weights_only=True, mmap=True)
            sd = sd.get("target_encoder", sd.get("model", sd))  # I-JEPA : encodeur cible, comme dans l'article
            self.m = timm.create_model(name, num_classes=0, **kw).eval()
            sd = {k.removeprefix("module."): v for k, v in sd.items()}
            if hasattr(self.m, "patch_embed"):
                from timm.models.vision_transformer import checkpoint_filter_fn
                sd = checkpoint_filter_fn(sd, self.m)
            miss = self.m.load_state_dict(sd, strict=False)
            assert not miss.missing_keys, miss.missing_keys[:5]
            print("clés ignorées :", miss.unexpected_keys[:4])
        else:
            self.m = timm.create_model(name, pretrained=pretrained, num_classes=0, **kw).eval()
        if sum(p.numel() for p in self.m.parameters()) > 3e8:
            self.m = self.m.to(torch.bfloat16)  # ViT-H : 1,3 Go au lieu de 2,5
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
    ap.add_argument("--file", help="fichier de poids officiel (I-JEPA .pth.tar, DINOv2, MAE, torchvision)")
    ap.add_argument("--size", type=int, default=224)
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--labels", nargs="+", required=True, help="aucune étiquette réelle n'est utilisée à l'entraînement")
    ap.add_argument("--chips", required=True)
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--n-test", type=int, default=400)
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--random", action="store_true", help="poids aléatoires : témoin")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.set_flush_denormal(True)
    torch.manual_seed(0)
    X, y = np.load(a.train + "_x.npy", mmap_mode="r")[:a.n], np.load(a.train + "_y.npy")[:a.n]
    Xt, yt = np.load(a.test + "_x.npy")[:a.n_test], np.load(a.test + "_y.npy")[:a.n_test]
    Xr, yr = zip(*[(q[0], q[1].yaw.values) for q in (load_real(f, a.chips, 0.8, 128) for f in a.labels)])
    Xr, yr = np.concatenate(Xr), np.concatenate(yr)
    enc = Frozen(a.model, a.size, not (a.random or a.file), a.file)
    t0 = time.time()
    Ft = feats(enc, Xt)
    ms = (time.time() - t0) / len(Xt) * 1000
    Ftr = feats(enc, X)
    R = [dihedral(Xr, yr, k) for k in range(4)]  # 4 rotations : retire le biais de vent dominant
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
        prob = lambda f: head(nz(f)).float().softmax(1)
        dec = lambda p: [q.numpy() for q in head.decode(p.clamp_min(1e-9).log())]
        pk = [prob(f) for f in Fr]
        one = summary(np.concatenate([dec(p)[0] for p in pk]), np.concatenate([r[1] for r in R]))
        yaw, conf = dec(sum(_bins_to_canonical(p, k) for k, p in enumerate(pk)) / 4)
        c = conf >= 0.6
        res = dict(model=a.model, random=a.random, size=a.size, n_train=len(y),
                   params_M=sum(p.numel() for p in enc.m.parameters()) / 1e6, latency_ms=ms,
                   extract_s=ext, train_s=time.time() - t1, synth=summary(dec(prob(Ft))[0], yt),
                   reel_1passe=one, reel_4rot=summary(yaw, yr), couverture=float(c.mean()),
                   reel_4rot_conf06=summary(yaw[c], yr[c]) if c.any() else None)
    json.dump(res, open(a.out + ".json", "w"), indent=1)
    s, r = res["synth"], res["reel_4rot"]
    print(f"{a.model}{' (aléatoire)' if a.random else ''} {res['params_M']:.0f}M {ms:.0f} ms/im | synth med {s['med']:.1f} flip {s['flip']:.2f}"
          f" | réel med {r['med']:.1f} MAE {r['mae']:.1f} <=10° {r['acc10']:.2f} flip {r['flip']:.2f} axe med {r['axis_med']:.1f} | conf {c.mean():.0%}")
