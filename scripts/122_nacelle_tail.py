"""Lire moins souvent à l'envers : un petit réseau à part apprend deux points, le moyeu et l'arrière de la nacelle (docs/protocole_solutions.md, essai 47).

    python scripts/79_laser_nets.py voisines --sorte ORTHOPHOTOS --tirage 5000 --graine 47 --out P/v_ORTHOPHOTOS     # puis SPOT : photos de France
    python scripts/122_nacelle_tail.py apprendre --tete points --packs P/v_ORTHOPHOTOS P/v_SPOT --laser P/laser --out P/points.pt
    python scripts/122_nacelle_tail.py apprendre --tete angle ... --out P/angle.pt      # témoin : mêmes images, même durée, sans les points
    python scripts/122_nacelle_tail.py regler --reseaux P/points.pt P/angle.pt --packs ... --examen P/examen     # poids du second avis -> results/sens_reglage.json
    python scripts/122_nacelle_tail.py verite --lots LOT34 LOT36                         # sens d'après les voisines -> results/sens_danemark.csv
    python scripts/122_nacelle_tail.py danemark --reseaux P/points.pt P/angle.pt --lots LOT34 LOT36 --part 0/4
    python scripts/122_nacelle_tail.py juger                                             # sans image -> results/sens_bilan.json

Le réseau livré garde l'axe : le nouveau ne sert qu'à choisir entre un sens et l'autre. L'angle ne peut donc pas devenir moins précis.
"""
import argparse
import importlib.util
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.data import center_crop
from eolien.engine import MODELS, NB, Engine, decode_yaw, softmax, to_canonical
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
S, GSD, STRIDE = 128, 0.4, 4  # vue fine de l'outil : pixels, mètres par pixel ; une case tous les 4 pixels
TAIL = np.arange(3.0, 13.1, 1.0)  # l'arrière de la nacelle : de 3 à 13 m derrière le moyeu
HARD, HELD = 6.0, 5  # poids des photos que le réseau livré lit à l'envers ; un lieu sur cinq est gardé pour régler
RADIUS, TIME, OTHERS, SPREAD = 5000, 900, 4, 10  # voisines : distance (m), secondes, nombre, accord (degrés)
TUNED, TRUTH, REPORT = ROOT / "results" / "sens_reglage.json", ROOT / "results" / "sens_danemark.csv", ROOT / "results" / "sens_bilan.json"
LECTURES, SURE = ROOT / "results" / "sens_lectures_*.csv", 0.8  # lectures danoises ; lecture nette


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def network(kind):
    """``points`` : l'encodeur livré, puis une carte par point. ``angle`` : le réseau livré, simplement affiné."""
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    from eolien.model import YawNet, _cbr
    if kind == "angle":
        return YawNet()

    class Points(nn.Module):
        def __init__(self):
            super().__init__()
            y = YawNet()
            self.body, w = y.body.net, (64, 128, 192, 256)
            self.lat = nn.ModuleList(nn.Conv2d(c, 48, 1) for c in w)
            self.dec = nn.ModuleList(_cbr(48, 48) for _ in range(3))
            self.out = nn.Conv2d(48, 2, 1)
            self.register_buffer("mean", y.mean)
            self.register_buffer("std", y.std)

        def forward(self, x):
            """Logits (B, 2, cases) : le moyeu, puis l'arrière."""
            x, f = (x - self.mean) / self.std, []
            for i in range(0, len(self.body), 6):
                x = self.body[i:i + 6](x)
                f.append(x)
            y = self.lat[3](f[4])
            for k in (2, 1, 0):
                y = self.dec[k](F.interpolate(y, scale_factor=2, mode="nearest") + self.lat[k](f[k + 1]))
            return self.out(y).flatten(2)

        def loss(self, z, xy, yaw):
            n = S // STRIDE
            g = (torch.arange(n, dtype=torch.float32) + 0.5) * STRIDE - 0.5
            a = torch.deg2rad(yaw)[:, None]
            d = torch.from_numpy(TAIL).float()[None] / GSD
            line = torch.stack([xy[:, :1] - d * a.sin(), xy[:, 1:] + d * a.cos()], 2)
            t = [torch.exp(-((g[None, None, None] - q[:, :, 0, None, None]) ** 2 + (g[None, None, :, None] - q[:, :, 1, None, None]) ** 2) / (2 * 3.0 ** 2)).sum(1).flatten(1) for q in (xy[:, None], line)]
            return sum(-(q / q.sum(1, keepdim=True).clamp_min(1e-9) * F.log_softmax(z[:, k], 1)).sum(1).mean() for k, q in enumerate(t))
    return Points()


def load(path):
    import torch
    w = torch.load(path, weights_only=True)
    m = network("angle" if "head.centers" in w else "points")
    m.load_state_dict(w)
    return m.eval()


# --- apprendre ---------------------------------------------------------------------------------------------------------------------------------------------------

def held(place):
    """Un lieu sur cinq n'apprend rien au réseau."""
    return sum(map(ord, str(place).split("_")[0] + str(place).split("_")[-1])) % HELD == 0


def view(pack, j, rng):
    """Une vue au hasard : image, position du moyeu, azimut. Mêmes tirages que 79_laser_nets.py."""
    import cv2
    q = pack.d.iloc[j]
    r, s = rng.uniform(0, 360), q.gsd / GSD * rng.uniform(0.85, 1.18)
    M = cv2.getRotationMatrix2D((q.x, q.y), -r, s)
    M[:, 2] += S / 2 - 0.5 - np.array([q.x, q.y]) + rng.normal(0, 1.6 / GSD * (2.5 if rng.random() < 0.3 else 1), 2)
    im = np.asarray(pack.X[j])
    im = cv2.GaussianBlur(im, (0, 0), 0.4 / s) if s < 0.9 else im
    x, xy, yaw = cv2.warpAffine(im, M, (S, S), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT), M[:, :2] @ [q.x, q.y] + M[:, 2], (q.label + r) % 360
    return (x[:, ::-1], [S - 1 - xy[0], xy[1]], -yaw % 360) if rng.random() < 0.5 else (x, xy, yaw)


def packs(a, T):
    out = [T.Pack(str(p), "machine", near=True) for p in a.packs] + ([T.Pack(str(a.laser), "machine")] if a.laser else [])
    for p in out:
        away = p.d.lieu.map(held).to_numpy()
        p.kept, p.rows = np.array([j for j in p.rows if away[j]]), np.array([j for j in p.rows if not away[j]])
        w = np.where(T.missed(p.d).to_numpy()[p.rows] > 150, HARD, 1.0)
        p.w = w / w.sum()
    return out


def apprendre(a):
    import torch
    T = sibling("79_laser_nets")
    torch.manual_seed(a.graine)
    torch.set_num_threads(a.coeurs)
    rng, P = np.random.default_rng(a.graine), packs(a, T)
    print([(len(p.rows), len(p.kept), round(float((p.w > p.w.min()).mean()), 4)) for p in P], flush=True)
    m, w = network(a.tete), torch.load(ROOT / "models" / "yaw.pt", weights_only=True)
    if a.tete == "angle":
        m.load_state_dict(w)
    else:
        m.body.load_state_dict({k[len("body.net."):]: v for k, v in w.items() if k.startswith("body.net.")})
    m = m.to(memory_format=torch.channels_last).train()
    old = set(map(id, m.body.parameters()))
    groups = [dict(params=list(m.body.parameters()), lr=a.lr), dict(params=[p for p in m.parameters() if id(p) not in old], lr=a.lr if a.tete == "angle" else 2e-3)]
    opt = torch.optim.AdamW(groups, weight_decay=0.03)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, [g["lr"] for g in groups], total_steps=a.pas, pct_start=0.12)
    share, t0, tot = [a.part_laser if a.laser and k == len(P) - 1 else (1 - a.part_laser * bool(a.laser)) / len(a.packs) for k in range(len(P))], time.time(), 0.0
    for it in range(a.pas):
        v = [view(p, j, rng) for p, n in zip(P, rng.multinomial(a.lot, share), strict=True) for j in rng.choice(p.rows, n, p=p.w)]
        x = T.tensor(np.stack([q[0] for q in v]), rng, 4.0).contiguous(memory_format=torch.channels_last)
        xy, yaw = torch.tensor(np.array([q[1] for q in v]), dtype=torch.float32), torch.tensor([q[2] for q in v], dtype=torch.float32)
        z = m(x)
        loss = m.loss(z, xy, yaw) if a.tete == "points" else m.head.loss(z, yaw)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        sch.step()
        tot += loss.item()
        if (it + 1) % 100 == 0:
            print(f"{a.tete} pas {it + 1}/{a.pas} perte {tot / 100:.3f} [{time.time() - t0:.0f}s]", flush=True)
            tot = 0.0
            torch.save(m.state_dict(), a.out)


# --- lire --------------------------------------------------------------------------------------------------------------------------------------------------------

def sides(P, yaw):
    """Logarithme du rapport des masses : dans le sens lu, contre à l'opposé."""
    k = np.round(yaw / 360 * NB).astype(int)[:, None] + np.arange(-6, 7)
    a, b = (np.take_along_axis(P, (k + s) % NB, 1).sum(1) for s in (0, NB // 2))
    return np.log((a + 1e-4) / (b + 1e-4))


def second(m, X, yaw):
    """Second avis sur le sens de ``yaw``, moyenné sur les 8 symétries : positif s'il confirme."""
    import torch
    n, points, out = S // STRIDE, hasattr(m, "lat"), 0
    for k in range(8):
        t = np.rot90(X, k % 4, axes=(1, 2))
        t = np.ascontiguousarray((t[:, :, ::-1] if k >= 4 else t)[..., ::-1])
        with torch.no_grad():
            z = torch.cat([m(torch.from_numpy(t[i:i + 64]).permute(0, 3, 1, 2).float()) for i in range(0, len(t), 64)]).numpy()
        if points:
            h = softmax(z.reshape(-1, n * n)).reshape(-1, 2, n, n)
            out = out + np.rot90(h[..., ::-1] if k >= 4 else h, -(k % 4), axes=(2, 3)) / 8
        else:
            out = out + to_canonical(softmax(z), k) / 8
    if not points:
        return sides(out, yaw)
    g = (np.arange(n) + 0.5) * STRIDE * GSD
    hub = np.stack([(out[:, 0].sum(1) * g).sum(1), (out[:, 0].sum(2) * g).sum(1)], 1)
    a = np.radians(yaw)
    dx, dy = g[None, None] - hub[:, 0, None, None], g[None, :, None] - hub[:, 1, None, None]
    along, across = dx * np.sin(a)[:, None, None] - dy * np.cos(a)[:, None, None], np.abs(dx * np.cos(a)[:, None, None] + dy * np.sin(a)[:, None, None])
    back, front = ((out[:, 1] * ((s * along > 1) & (across < 5))).sum((1, 2)) for s in (-1, 1))
    return np.log((back + 1e-4) / (front + 1e-4))


def opinions(nets, X):
    """Lecture du réseau livré, puis l'avis de chaque réseau sur son sens."""
    E, P = Engine(MODELS, threads=1), 0
    for k in range(8):
        t = np.rot90(X, k % 4, axes=(1, 2))
        P = P + to_canonical(softmax(E._run("yaw", t[:, :, ::-1] if k >= 4 else t)), k) / 8
    yaw, conf = decode_yaw(P)
    return pd.DataFrame(dict(lu=yaw.round(1), confiance=conf.round(3), livre=sides(P, yaw).round(3)) | {k: second(m, X, yaw).round(3) for k, m in nets.items()})


def regler(a):
    """Poids de chaque second avis, par régression sur les lieux gardés de côté et sur le cinquième essai laser, déjà ouvert."""
    import torch
    torch.set_num_threads(a.coeurs)
    T, nets, D = sibling("79_laser_nets"), {p.stem: load(p) for p in a.reseaux}, []
    jobs = [(Path(q).name, p, p.kept) for q, p in zip([*a.packs, a.laser], packs(a, T), strict=True)]
    e = T.Pack(str(a.examen), "machine")
    near = e.d.id.map(pd.read_csv(ROOT / "results/laser_points.csv").set_index("id").minutes) <= 10
    for name, p, rows in [*jobs, ("examen", e, np.flatnonzero(near & (e.d.presence >= 0.5)))]:
        X = np.stack([center_crop(np.asarray(p.X[j]), p.d.gsd[j], GSD, S, p.d.x[j], p.d.y[j]) for j in rows])
        D.append(opinions(nets, X).assign(jeu=name, label=p.d.label.to_numpy()[rows]))
    d = pd.concat(D, ignore_index=True)
    d["e"] = np.abs(diff(d.lu, d.label))
    d = d[(d.e < 25) | (d.e > 155)]
    good, out = (d.e < 25).to_numpy(), {}
    for k in nets:
        x, w = d[["livre", k]].to_numpy(), np.zeros(2)
        for _ in range(50):  # Newton, sans constante : aucun sens n'est préféré d'avance
            p = 1 / (1 + np.exp(-x @ w))
            w += np.linalg.solve((x * (p * (1 - p))[:, None]).T @ x + 1e-2 * np.eye(2), x.T @ (good - p) - 1e-2 * w)
        out[k] = w.round(4).tolist()
        wrong = (x @ w > 0) != good
        print(k, w.round(3), {j: (int((~good[d.jeu == j]).sum()), int(wrong[d.jeu == j].sum()), int((d.jeu == j).sum())) for j in d.jeu.unique()}, "(à l'envers avant, après, photos)", flush=True)
    TUNED.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")


# --- le Danemark -------------------------------------------------------------------------------------------------------------------------------------------------

def verite(a):
    """Direction moyenne d'au moins quatre voisines bien lues, d'accord entre elles, sur les photos du même quart d'heure. La machine elle-même n'y entre pas."""
    out = []
    for lot in a.lots:
        d = pd.concat([pd.read_csv(f, dtype={"gsrn": str}) for f in sorted(lot.glob("lu_*.csv"))]).reset_index(drop=True)
        d["lot"], d["t"], d["voisines"] = lot.name, [v.timestamp() for v in pd.to_datetime(d.heure, format="ISO8601", utc=True)], np.nan
        d["x"], d["y"], sure = d.lon * np.cos(np.radians(56)) * 111320, d.lat * 111320, (d.confiance >= 0.9) & (d.presence >= 0.8)
        for _, g in d.groupby(d.heure.str[:10]):
            s = g[sure[g.index]]
            x, y, t, who, z = s.x.to_numpy(), s.y.to_numpy(), s.t.to_numpy(), s.gsrn.to_numpy(), np.exp(1j * np.radians(s.lu.to_numpy()))
            for r in g.itertuples():
                k = (np.hypot(x - r.x, y - r.y) < RADIUS) & (np.abs(t - r.t) < TIME) & (who != r.gsrn)
                if len(set(who[k])) >= OTHERS:
                    m = pd.Series(z[k]).groupby(who[k]).mean().to_numpy()
                    m = (m / np.abs(m)).mean()
                    if np.degrees(np.sqrt(-2 * np.log(abs(m)))) <= SPREAD:
                        d.loc[r.Index, "voisines"] = round(float(np.degrees(np.angle(m)) % 360), 1)
        out.append(d)
    d = pd.concat(out)
    d = d[d.voisines.notna() & (d.presence >= 0.5)]
    d[["lot", "gsrn", "annee", "photo", "voisines"]].to_csv(TRUTH, index=False)
    print(len(d), "photos", d.gsrn.nunique(), "machines")


def danemark(a):
    import cv2
    import torch
    torch.set_num_threads(1)
    (part, parts), nets, folder = map(int, a.part.split("/")), {p.stem: load(p) for p in a.reseaux}, {p.name: p for p in a.lots}
    d, E, X = pd.read_csv(TRUTH, dtype={"gsrn": str}).iloc[part::parts].reset_index(drop=True), Engine(MODELS, threads=1), []
    for i in range(0, len(d), 64):
        ims = [cv2.resize(cv2.imread(str(folder[r.lot] / "vues" / f"{r.gsrn}_{r.photo}.jpg")), (256, 256), interpolation=cv2.INTER_AREA) for r in d.iloc[i:i + 64].itertuples()]
        X += [center_crop(im, 0.5, GSD, S, *h) for im, h in zip(ims, E.locate(ims, 0.5)[0][:, 0], strict=True)]
    pd.concat([d, opinions(nets, np.stack(X))], axis=1).to_csv(ROOT / "results" / f"sens_lectures_{part}.csv", index=False)


def juger():
    """Réseau livré, puis les deux seconds avis, sur les photos danoises. Les intervalles tirent les machines au sort."""
    d, W = pd.concat([pd.read_csv(f, dtype={"gsrn": str}) for f in LECTURES.parent.glob(LECTURES.name)]), json.loads(TUNED.read_text("utf-8"))
    far = np.abs(diff(d.lu, d.voisines)).to_numpy()
    wrong = {"livre": far > 150}
    for k, (a, b) in W.items():
        turned = (a * d.livre + b * d[k]).to_numpy() < 0
        wrong[k] = np.where(turned, far < 30, far > 150)
    _, who = np.unique(d.gsrn, return_inverse=True)
    n, sure, rng = who.max() + 1, (d.confiance >= SURE).to_numpy(), np.random.default_rng(47)
    draws = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(4000)])

    def fewer(a, b):
        """De combien ``b`` se trompe moins que ``a``, et l'intervalle à 95 %."""
        t = np.bincount(who, a.astype(float) - b, minlength=n)
        return dict(de_moins=int(t.sum()), de_95=np.quantile(draws @ t, (0.025, 0.975)).round(1).tolist())
    out = dict(photos=len(d), machines=int(n), a_l_envers={k: int(v.sum()) for k, v in wrong.items()}, a_l_envers_nettes={k: int(v[sure].sum()) for k, v in wrong.items()}, photos_nettes=int(sure.sum()),
               corrigees={k: int((wrong["livre"] & ~wrong[k]).sum()) for k in W}, gatees={k: int((~wrong["livre"] & wrong[k]).sum()) for k in W},
               points_face_au_livre=fewer(wrong["livre"], wrong["points"]), points_face_au_temoin=fewer(wrong["angle"], wrong["points"]))
    q = out["points_face_au_livre"]
    out["critere_106"] = bool(q["de_moins"] >= out["a_l_envers"]["livre"] / 3 and q["de_95"][0] > 0)
    out["critere_107"] = bool(out["points_face_au_temoin"]["de_95"][0] > 0)
    out["critere_108"] = bool(out["a_l_envers_nettes"]["points"] <= out["a_l_envers_nettes"]["livre"])
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["apprendre", "regler", "verite", "danemark", "juger"])
    ap.add_argument("--tete", choices=["points", "angle"], default="points")
    ap.add_argument("--packs", type=Path, nargs="*", default=[])
    ap.add_argument("--laser", type=Path)
    ap.add_argument("--examen", type=Path)
    ap.add_argument("--reseaux", type=Path, nargs="*", default=[])
    ap.add_argument("--lots", type=Path, nargs="*", default=[])
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--pas", type=int, default=800)
    ap.add_argument("--lot", type=int, default=64)
    ap.add_argument("--part-laser", type=float, default=0.25)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--graine", type=int, default=47)
    ap.add_argument("--coeurs", type=int, default=2)
    ap.add_argument("--out", type=Path)
    A = ap.parse_args()
    juger() if A.etape == "juger" else dict(apprendre=apprendre, regler=regler, verite=verite, danemark=danemark)[A.etape](A)
