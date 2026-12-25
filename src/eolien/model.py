"""Réseaux et têtes angulaires."""
from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F

MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def autocast():
    """Calcul en bfloat16 sur les processeurs qui le savent faire. Ailleurs il est simulé, et trois fois plus lent que float32."""
    try:
        with open("/proc/cpuinfo") as h:
            flags = h.read()
        fast = "amx_bf16" in flags or "avx512_bf16" in flags
    except OSError:
        fast = False
    return torch.autocast("cpu", torch.bfloat16, enabled=fast)


class TinyCNN(nn.Module):
    """CNN compact (~2 M paramètres). Garde une grille 4x4 : la position relative
    nacelle/rotor porte l'information avant/arrière."""

    def __init__(self, width=32):
        super().__init__()
        layers, c = [], 3
        for o in (width, 2 * width, 4 * width, 6 * width, 8 * width):
            layers += [nn.Conv2d(c, o, 3, 2, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True),
                       nn.Conv2d(o, o, 3, 1, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True)]
            c = o
        self.net, self.num_features = nn.Sequential(*layers), c

    def forward(self, x):
        return self.net(x)


class AngleHead(nn.Module):
    """``bins`` : classification circulaire à cible von Mises. ``vec`` : (sin, cos)."""

    def __init__(self, c, kind="bins", n_bins=72, grid=4, hidden=256, drop=0.2):
        super().__init__()
        self.kind, self.n_bins = kind, n_bins
        out = n_bins if kind == "bins" else 2
        self.net = nn.Sequential(nn.AdaptiveAvgPool2d(grid), nn.Conv2d(c, 64, 1), nn.ReLU(True), nn.Flatten(),
                                 nn.Dropout(drop), nn.Linear(64 * grid * grid, hidden), nn.ReLU(True),
                                 nn.Linear(hidden, out))
        self.register_buffer("centers", torch.arange(n_bins) * 2 * math.pi / n_bins)

    def forward(self, f):
        return self.net(f)

    def loss(self, z, yaw_deg, kappa=60.0):
        a = torch.deg2rad(yaw_deg)
        if self.kind == "vec":
            t = torch.stack([a.sin(), a.cos()], 1)
            return (1 - F.cosine_similarity(z, t)).mean() + 0.1 * (z.norm(dim=1) - 1).square().mean()
        t = F.softmax(kappa * torch.cos(a[:, None] - self.centers[None]), 1)
        return -(t * F.log_softmax(z, 1)).sum(1).mean()

    def decode(self, z):
        """Renvoie (azimut en degrés, confiance dans [0, 1])."""
        if self.kind == "vec":
            return torch.rad2deg(torch.atan2(z[:, 0], z[:, 1])) % 360, z.norm(dim=1).clamp(max=1)
        p = F.softmax(z, 1)
        # Moyenne circulaire locale autour du mode : précision sous le pas de 5°.
        k = p.argmax(1, keepdim=True)
        idx = (k + torch.arange(-3, 4, device=z.device)) % self.n_bins
        w, c = p.gather(1, idx), self.centers[idx]
        ang = torch.atan2((w * c.sin()).sum(1), (w * c.cos()).sum(1))
        return torch.rad2deg(ang) % 360, w.sum(1)


class YawNet(nn.Module):
    def __init__(self, backbone="tiny", head="bins", pretrained=False, size=128):
        super().__init__()
        if backbone == "tiny":
            self.body = TinyCNN()
            c = self.body.num_features
        else:
            import timm
            self.body = timm.create_model(backbone, pretrained=pretrained, features_only=True, out_indices=(-1,))
            c = self.body.feature_info.channels()[-1]
        self.head = AngleHead(c, head)
        self.register_buffer("mean", torch.tensor(MEAN).view(1, 3, 1, 1) * 255)
        self.register_buffer("std", torch.tensor(STD).view(1, 3, 1, 1) * 255)

    def forward(self, x):
        """``x`` : RGB, 0-255."""
        f = self.body((x - self.mean) / self.std)
        return self.head(f[0] if isinstance(f, (list, tuple)) else f)


def _cbr(i, o, s=1):
    return nn.Sequential(nn.Conv2d(i, o, 3, s, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True))


class HubNet(nn.Module):
    """Localise le moyeu dans une vue large, ou répond « pas d'éolienne ».

    Une seule softmax sur les 40x40 cases de la carte et une classe « absent » :
    la probabilité de présence sort donc du même calcul que la position."""

    def __init__(self, ch=(24, 48, 96, 128, 160), size=160):
        super().__init__()
        self.enc = nn.ModuleList(nn.Sequential(_cbr(i, o, 2), _cbr(o, o)) for i, o in zip((3,) + ch[:-1], ch, strict=True))
        self.lat = nn.ModuleList(nn.Conv2d(c, 48, 1) for c in ch[1:])
        self.dec = nn.ModuleList(_cbr(48, 48) for _ in range(3))
        self.heat = nn.Conv2d(48, 1, 1)
        self.none = nn.Linear(ch[-1], 1)
        self.stride, self.size = 4, size
        self.register_buffer("mean", torch.tensor(MEAN).view(1, 3, 1, 1) * 255)
        self.register_buffer("std", torch.tensor(STD).view(1, 3, 1, 1) * 255)

    def forward(self, x):
        """Renvoie les logits (B, 1 + cases) ; indice 0 = « pas d'éolienne »."""
        x, f = (x - self.mean) / self.std, []
        for e in self.enc:
            x = e(x)
            f.append(x)
        none = self.none(x.mean((2, 3)))
        y = self.lat[3](f[4])
        for k in (2, 1, 0):
            y = self.dec[k](F.interpolate(y, scale_factor=2, mode="nearest") + self.lat[k](f[k + 1]))
        return torch.cat([none, self.heat(y).flatten(1)], 1)

    def loss(self, z, xy, sigma=0.8):
        """``xy`` : position du moyeu en pixels d'entrée ; NaN = absent."""
        n = self.size // self.stride
        g = torch.arange(n, dtype=torch.float32)
        c = (xy.nan_to_num(-1e4) + 0.5) / self.stride - 0.5
        d2 = (g[None, None] - c[:, 0, None, None]) ** 2 + (g[None, :, None] - c[:, 1, None, None]) ** 2
        t = F.softmax(-d2.flatten(1) / (2 * sigma ** 2), 1)
        absent = xy[:, 0].isnan().float()[:, None]
        t = torch.cat([absent, t * (1 - absent)], 1)
        return -(t * F.log_softmax(z, 1)).sum(1).mean()

    def decode(self, z, prior=None):
        """(x, y) en pixels d'entrée et probabilité de présence. ``prior`` : log-poids par case (B, cases)."""
        n = self.size // self.stride
        p = F.softmax(z, 1)
        q = p[:, 1:] if prior is None else p[:, 1:] * prior.exp()
        k = q.argmax(1)
        j, i = k // n, k % n
        o = torch.arange(-2, 3)
        jj, ii = (j[:, None] + o).clamp(0, n - 1), (i[:, None] + o).clamp(0, n - 1)
        w = q.view(-1, n, n)[torch.arange(len(q))[:, None, None], jj[:, :, None], ii[:, None, :]]
        s = w.sum((1, 2)).clamp_min(1e-12)
        x, y = (w.sum(1) * ii).sum(1) / s, (w.sum(2) * jj).sum(1) / s
        return torch.stack([(x + 0.5) * self.stride - 0.5, (y + 0.5) * self.stride - 0.5], 1), 1 - p[:, 0]
