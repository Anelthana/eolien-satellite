"""Réseaux d'angle affinés sur les vraies orientations mesurées au laser (docs/protocole_reseau.md).

    python scripts/79_laser_nets.py vignettes --photos train --verite data/laser_points_orientations.csv --out paquets/laser   # ce que les réseaux livrés regardent, avec la vérité
    python scripts/79_laser_nets.py vignettes --photos images --out paquets/sat          # sans vérité : images.csv (id, lon, lat, utc), images/ph/<id>.tif
    python scripts/79_laser_nets.py croiser --laser paquets/laser --memoire paquets/sat  # cinq parts : chaque lieu est jugé par un réseau qui ne l'a pas vu
    python scripts/79_laser_nets.py apprendre --laser paquets/laser --memoire paquets/sat --out nouveaux   # les deux réseaux du candidat

Seuls les deux réseaux d'angle changent (machine et ombre). Ceux qui disent s'il y a une machine, et où, restent ceux de l'outil livré.
Pour ne rien oublier de ce que l'outil sait déjà, les images sans vérité servent aussi : sur elles, le nouveau réseau doit répondre comme l'ancien.
"""
import argparse
import copy
import json
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from eolien.engine import Engine, decode_yaw
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
SIDE, KINDS = dict(machine=200, ombre=224), dict(machine=("yaw", 0.4), ombre=("shadow_yaw", 0.8))  # côté gardé (pixels) ; réseau, et mètres par pixel de son entrée
KAPPA, FOLDS = 60.0, 5
ENGINE = None


# --- ce que les réseaux regardent -------------------------------------------------------------------------------------------------------------------------------

class Memo(Engine):
    """L'outil livré, qui garde ce que ses réseaux ont regardé."""

    def predict(self, imgs, gsd, centers=None, min_weight=0.1, kind=""):
        r = super().predict(imgs, gsd, centers, min_weight, kind)
        self.seen += [(kind, im, gsd, r["hub"][k], r["probs"][k]) for k, im in enumerate(imgs)]
        return r


def start(models):
    global ENGINE
    ENGINE = Memo(models, threads=1) if models else Memo(threads=1)


def keep(im, gsd, hub, side):
    """Carré de ``side`` pixels autour du moyeu, sans rééchantillonner sauf si l'image est plus fine que 0,4 m : (image, mètres par pixel, moyeu)."""
    from eolien.data import center_crop
    if gsd < 0.4:
        return center_crop(im, gsd, 0.4, side, *hub), 0.4, (side / 2, side / 2)
    x, y = (int(np.floor(v)) for v in hub)
    big = cv2.copyMakeBorder(im, side, side, side, side, cv2.BORDER_REFLECT)
    return big[y + side - side // 2:y + side + side // 2, x + side - side // 2:x + side + side // 2], gsd, (hub[0] - x + side // 2, hub[1] - y + side // 2)


def look(job):
    """Une photo, une machine : ce que voient les deux réseaux d'angle, ce qu'ils répondent, et la vraie orientation dans leur repère si elle est connue."""
    from eolien.pipeline import Settings, process_scene
    folder, w = job
    ENGINE.seen = []
    s = Settings(use_context=False, **(dict(acquired=w["utc"]) if isinstance(w.get("utc"), str) else dict(use_shadow=False)))
    try:
        r = process_scene(f"{folder}/ph/{w['id']}.tif", [dict(id="0", lon=w["lon"], lat=w["lat"])], ENGINE, s)[0][0]
    except (OSError, ValueError) as e:
        return w["id"], str(e), {}
    out = {}
    for name, kind, yaw, conf in (("machine", "", r["machine_yaw_deg"], r["machine_confidence"]), ("ombre", "shadow_", r["shadow_yaw_deg"], r["shadow_confidence"])):
        last = [q for q in ENGINE.seen if q[0] == kind]
        if not last or yaw is None:
            continue
        _, im, gsd, hub, P = last[-1]
        im, g, at = (im, 0.8, hub) if name == "ombre" else keep(im, gsd, hub, SIDE[name])
        turned = float(diff(decode_yaw(P[None])[0][0], yaw))  # du nord vrai au repère que voit le réseau
        out[name] = im, dict(id=w["id"], lieu=w.get("lieu", w["id"]), gsd=g, x=round(float(at[0]), 2), y=round(float(at[1]), 2), lu=round(yaw, 2), nettete=round(conf, 4), presence=round(r["presence"], 3), statut=r["status"],
                             repere=round(turned, 3), label=round((w["laser"] + turned) % 360, 2) if np.isfinite(w.get("laser", np.nan)) else np.nan)
    return w["id"], "", out


def vignettes(a):
    d = pd.read_csv(a.verite or a.photos / "images.csv")
    if a.verite and "meme_instant" in d:  # la photo et le laser du même vol, et deux passages d'accord entre eux
        d = d[(d.meme_instant == 1) & ~(d.ecart_passages > 10)]
    if "utc" not in d and "vol_utc" in d:
        d["utc"] = [f"{datetime.fromisoformat(j) + timedelta(hours=float(h)):%Y-%m-%dT%H:%M:%SZ}" for j, h in zip(d.jour, d.vol_utc.fillna(d.photo_utc), strict=True)]
    if "lieu" not in d:
        d["lieu"] = [f"{x:.0f}_{y:.0f}" for x, y in zip(d.lon * 20, d.lat * 25)]  # cases d'environ 4 km
    d = d[[(a.photos / "ph" / f"{i}.tif").exists() for i in d.id]]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    found = dict(machine=[], ombre=[])
    with ProcessPoolExecutor(a.processus, get_context("spawn"), initializer=start, initargs=(a.models,)) as ex:
        for i, error, out in ex.map(look, [(str(a.photos), w) for w in d.to_dict("records")], chunksize=8):
            if error:
                print(i, error, flush=True)
            for k, v in out.items():
                found[k].append(v)
    for k, v in found.items():
        if v:
            np.save(f"{a.out}_{k}.npy", np.stack([q[0] for q in v]))
            t = pd.DataFrame([q[1] for q in v])
            t.to_csv(f"{a.out}_{k}.csv", index=False)
            gap = np.abs(diff(t.lu, t.label - t.repere)) if t.label.notna().any() else None
            print(k, len(t), "vignettes sur", len(d), "photos", "" if gap is None else f"| écart au laser, réseau livré : médiane {gap.median():.2f}°, plus de 30° : {(gap > 30).sum()}")


# --- l'apprentissage --------------------------------------------------------------------------------------------------------------------------------------------

class Pack:
    """Vignettes d'une sorte (machine ou ombre), avec leurs repères."""

    def __init__(self, prefix, kind, some=None):
        self.X, self.d, self.kind = np.load(f"{prefix}_{kind}.npy", mmap_mode="r"), pd.read_csv(f"{prefix}_{kind}.csv"), kind
        ok = (self.d.presence >= 0.5) & (self.d.nettete >= 0.3)
        if self.d.label.notna().any():  # une machine qui a tourné entre la photo et le laser, ou une lecture à l'envers : dans le doute, dehors
            ok &= np.abs(diff(self.d.lu, self.d.label - self.d.repere)) < 25
        self.rows = np.flatnonzero(ok if some is None else ok & some)

    def draw(self, j, rng, S=128):
        """Une vue au hasard de la vignette ``j`` : mêmes tirages que 14_train_two_stage.py et 35_train_sun_view.py."""
        q, G = self.d.iloc[j], KINDS[self.kind][1]
        if self.kind == "machine":
            r, s = rng.uniform(0, 360), q.gsd / G * rng.uniform(0.85, 1.18)
            off = rng.normal(0, 1.6 / G * (2.5 if rng.random() < 0.3 else 1), 2)
            M = cv2.getRotationMatrix2D((q.x, q.y), -r, s)
            M[:, 2] += S / 2 - 0.5 - np.array([q.x, q.y]) + off
            im = np.asarray(self.X[j])
            im = cv2.GaussianBlur(im, (0, 0), 0.4 / s) if s < 0.9 else im
        else:
            r, s = rng.normal(0, 1.5), np.exp(rng.normal(0, 0.06, 2)) * np.exp(rng.normal(0, 0.05))
            t = np.radians(r)
            A = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]) * s
            M = np.c_[A, (S - 1) / 2 + rng.normal(0, 1.8 * (3 if rng.random() < 0.3 else 1), 2) - A @ [q.x, q.y]]
            im = np.asarray(self.X[j])
        x, yaw = cv2.warpAffine(im, M.astype(np.float32), (S, S), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT), (q.label + r) % 360
        return (x[:, ::-1], -yaw % 360) if rng.random() < 0.5 else (x, yaw)


def views(pack, n, rng):
    v = [pack.draw(j, rng) for j in rng.choice(pack.rows, n)]
    return np.stack([q[0] for q in v]), np.array([q[1] for q in v], np.float32)


def tensor(x, rng, coarse):
    """Couleurs, lumière et finesse tirées au hasard ; ``coarse`` : jusqu'à combien de fois plus grossier."""
    import torch
    import torch.nn.functional as F
    x = torch.from_numpy(np.ascontiguousarray(x[..., ::-1])).permute(0, 3, 1, 2).float()
    b, S = len(x), x.shape[-1]
    x = x * torch.empty(b, 3, 1, 1).uniform_(0.87, 1.13) * torch.empty(b, 1, 1, 1).uniform_(0.72, 1.28)
    x = (x + torch.empty(b, 1, 1, 1).uniform_(-22, 22)).clamp(0, 255)
    if rng.random() < 0.45:
        m = max(8, round(S / np.exp(rng.uniform(0, np.log(coarse)))))
        x = F.interpolate(F.interpolate(x, size=m, mode="bilinear", antialias=True), size=S, mode="bicubic").clamp(0, 255)
    return x.contiguous(memory_format=torch.channels_last)


def tune(kind, truth, memory, steps, lr, share, seed, threads, bs=64):
    """Le réseau livré, repris sur les vraies orientations ; sur les images sans vérité, il doit répondre comme avant."""
    import torch
    import torch.nn.functional as F

    from eolien.model import autocast
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    rng, amp, old = np.random.default_rng(seed), autocast(), delivered(kind).to(memory_format=torch.channels_last)
    new = copy.deepcopy(old).train()
    opt = torch.optim.AdamW(new.parameters(), lr, weight_decay=0.03)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps, pct_start=0.12)
    known = round(bs * share) if memory else bs
    begin = time.time()
    for it in range(steps):
        parts = [views(truth, known, rng)] + [views(m, n, rng) for m, n in zip(memory, np.diff(np.linspace(0, bs - known, len(memory) + 1).round().astype(int)), strict=True)]
        x, yaw = tensor(np.concatenate([q[0] for q in parts]), rng, 4.0 if kind == "machine" else 2.2), torch.from_numpy(np.concatenate([q[1] for q in parts]))
        with torch.no_grad(), amp:
            before = old(x[known:]).float() if known < bs else None
        with amp:
            z = new(x)
        loss = new.head.loss(z[:known].float(), yaw[:known], KAPPA) * known / bs
        if before is not None:
            loss = loss - (F.softmax(before, 1) * F.log_softmax(z[known:].float(), 1)).sum(1).mean() * (bs - known) / bs
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        sch.step()
        if (it + 1) % max(1, steps // 4) == 0:
            print(f"  {kind} pas {it + 1}/{steps} perte {loss.item():.3f} [{time.time() - begin:.0f} s]", flush=True)
    return new.eval()


def answer(net, pack, rows, S=128):
    """Probabilités du réseau sur des vignettes centrées, moyennées sur les mêmes symétries que l'outil."""
    import torch

    from eolien.data import center_crop
    from eolien.engine import softmax, to_canonical
    G, sym = KINDS[pack.kind][1], range(8) if pack.kind == "machine" else (0, 4)
    X, P = np.stack([center_crop(np.asarray(pack.X[j]), pack.d.gsd[j], G, S, pack.d.x[j], pack.d.y[j]) for j in rows]), 0
    for k in sym:
        t = np.rot90(X, k % 4, axes=(1, 2))
        t = t[:, :, ::-1] if k >= 4 else t
        with torch.no_grad():
            z = np.concatenate([net(torch.from_numpy(np.ascontiguousarray(t[i:i + 128, ..., ::-1])).permute(0, 3, 1, 2).float()).numpy() for i in range(0, len(t), 128)])
        P = P + to_canonical(softmax(z), k) / len(sym)
    return P


def gaps(net, pack, rows):
    yaw, conf = decode_yaw(answer(net, pack, rows))
    return diff(yaw, pack.d.label.to_numpy()[rows]), conf


def folds(d, n=FOLDS):
    """La part de chaque ligne. Les cases voisines vont ensemble : un parc, ou deux parcs qui se touchent, ne sont jamais à la fois appris et jugés."""
    from scipy.sparse.csgraph import connected_components
    names = np.unique(d.lieu)
    cells = np.array([[int(v) for v in s.split("_")] for s in names])
    _, group = connected_components(np.abs(cells[:, None] - cells[None]).max(2) <= 1)
    many = d.lieu.map(dict(zip(names, group, strict=True))).to_numpy()
    part, load = {}, np.zeros(n, int)
    for g, size in sorted(zip(*np.unique(many, return_counts=True), strict=True), key=lambda q: -q[1]):  # du plus grand au plus petit, toujours dans la part la moins pleine
        part[g] = int(load.argmin())
        load[part[g]] += size
    return np.array([part[g] for g in many])


def mixed(old, new, share):
    """Moyenne des poids de deux réseaux : ``share`` du nouveau, le reste de l'ancien."""
    if share == 1:
        return new
    net, a, b = copy.deepcopy(new), old.state_dict(), new.state_dict()
    net.load_state_dict({k: (1 - share) * a[k] + share * v if v.is_floating_point() else v for k, v in b.items()})
    return net.eval()


def told(gap):
    g = np.abs(gap)
    return dict(n=len(g), mediane=round(float(np.median(g)), 2), moyenne=round(float(np.minimum(g, 30).mean()), 2), a_moins_de_5=round(float((g < 5).mean()), 3), a_moins_de_10=round(float((g < 10).mean()), 3), plus_de_30=int((g > 30).sum()))


def packs(a, kind, some=None):
    return Pack(a.laser, kind, some), [Pack(m, kind) for m in a.memoire]


def delivered(kind):
    import torch

    from eolien.model import YawNet
    net = YawNet()
    net.load_state_dict(torch.load(ROOT / f"models/{KINDS[kind][0]}.pt", weights_only=True))
    return net.eval()


def croiser(a):
    """Chaque lieu est jugé par un réseau qui ne l'a pas vu ; le réseau livré est jugé sur les mêmes images."""
    out, table = {}, []
    for kind in a.sortes:
        old, whole = delivered(kind), Pack(a.laser, kind)
        part, rows = folds(whole.d), np.flatnonzero(whole.d.presence >= 0.5)
        names, G = ["livre"] + [f"nouveau_{m:g}" for m in a.melanges], []
        for k in range(a.parts):
            mine = rows[part[rows] == k]
            new = tune(kind, *packs(a, kind, part != k), a.pas, a.lr, a.part_laser, k, a.coeurs)
            G.append(np.array([gaps(n, whole, mine)[0] for n in [old] + [mixed(old, new, m) for m in a.melanges]]))
            table.append(pd.DataFrame(dict(sorte=kind, part=k, id=whole.d.id.to_numpy()[mine], **dict(zip(names, G[-1].round(2), strict=True)))))
            print(kind, "part", k, {n: told(v) for n, v in zip(names, G[-1], strict=True)}, flush=True)
        out[kind] = {n: told(v) for n, v in zip(names, np.concatenate(G, 1), strict=True)}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.out:
        a.out.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        pd.concat(table).to_csv(a.out.with_suffix(".csv"), index=False)


def apprendre(a):
    """Le candidat : les deux réseaux d'angle, appris sur tout le paquet laser, puis mêlés aux réseaux livrés."""
    import torch
    a.out.mkdir(parents=True, exist_ok=True)
    for k, kind in enumerate(a.sortes):
        new = tune(kind, *packs(a, kind), a.pas, a.lr, a.part_laser, a.graine + k, a.coeurs)
        torch.save(mixed(delivered(kind), new, a.melanges[-1]).state_dict(), a.out / f"{KINDS[kind][0]}.pt")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["vignettes", "croiser", "apprendre"])
    ap.add_argument("--photos", type=Path)
    ap.add_argument("--verite", type=Path)
    ap.add_argument("--models", help="« vignettes » : autres réseaux que ceux du paquet")
    ap.add_argument("--processus", type=int, default=4)
    ap.add_argument("--laser", type=Path)
    ap.add_argument("--memoire", type=Path, nargs="*", default=[])
    ap.add_argument("--sortes", nargs="+", default=["machine", "ombre"])
    ap.add_argument("--pas", type=int, default=600)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--part-laser", type=float, default=0.5)
    ap.add_argument("--melanges", type=float, nargs="+", default=[1.0], help="part du nouveau réseau dans la moyenne des poids ; « apprendre » prend la dernière")
    ap.add_argument("--parts", type=int, default=FOLDS)
    ap.add_argument("--coeurs", type=int, default=4)
    ap.add_argument("--graine", type=int, default=0)
    ap.add_argument("--out", type=Path)
    A = ap.parse_args()
    dict(vignettes=vignettes, croiser=croiser, apprendre=apprendre)[A.etape](A)
