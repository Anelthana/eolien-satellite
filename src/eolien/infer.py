"""Inférence : une vignette centrée sur une éolienne -> azimut du rotor + confiance."""
from __future__ import annotations

import numpy as np
import torch

from .data import center_crop
from .model import YawNet


def _bins_to_canonical(p: torch.Tensor, k: int) -> torch.Tensor:
    """Ramène les probabilités prédites sur l'image transformée n° ``k`` (cf.
    ``data.dihedral``) dans le repère d'origine. Exact, car 90° = 18 classes de 5°."""
    n = p.shape[1]
    if k >= 4:  # le miroir a transformé a en -a
        p = p[:, (-torch.arange(n)) % n]
    return torch.roll(p, (k % 4) * n // 4, dims=1)


class YawEstimator:
    def __init__(self, weights: str, backbone="tiny", gsd=0.8, px=128, tta=True):
        self.m = YawNet(backbone, "bins").eval()
        self.m.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
        self.gsd, self.px, self.tta = gsd, px, tta

    @torch.no_grad()
    def predict(self, imgs, src_gsd: float, centers=None, bs=128) -> dict:
        """``imgs`` : vignettes BGR uint8, nord en haut, à ``src_gsd`` m/px."""
        X = np.stack([center_crop(im, src_gsd, self.gsd, self.px, *(centers[i] if centers is not None else ()))
                      for i, im in enumerate(imgs)])
        x = torch.from_numpy(X[..., ::-1].copy()).permute(0, 3, 1, 2).float()
        P = []
        for i in range(0, len(x), bs):
            b, acc = x[i:i + bs], 0
            for k in range(8 if self.tta else 1):
                t = torch.rot90(b, k % 4, dims=(2, 3))
                t = t.flip(3) if k >= 4 else t
                with torch.autocast("cpu", torch.bfloat16):
                    z = self.m(t.contiguous(memory_format=torch.channels_last))
                acc = acc + _bins_to_canonical(z.float().softmax(1), k)
            P.append(acc / (8 if self.tta else 1))
        p = torch.cat(P)
        yaw, conf = self.m.head.decode(p.clamp_min(1e-9).log())
        return dict(yaw=yaw.numpy(), conf=conf.numpy(), probs=p.numpy())
