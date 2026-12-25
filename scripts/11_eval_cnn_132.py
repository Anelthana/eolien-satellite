"""Évalue le CNN exactement comme les encodeurs gelés de 07_probe_frozen.py (132 images, 4 rotations)."""
import json
import sys
import time

import numpy as np
import torch

from eolien.angles import summary
from eolien.data import dihedral, load_real
from eolien.infer import _bins_to_canonical
from eolien.model import YawNet

torch.set_num_threads(4)
chips, out, labels, models = sys.argv[1], sys.argv[2], sys.argv[3].split(","), sys.argv[4:]
S = [load_real(f, chips, 0.8, 128) for f in labels]
X, y = np.concatenate([s[0] for s in S]), np.concatenate([s[1].yaw.values for s in S])
res = {}
for spec in models:
    name, path = spec.split("=")
    m = YawNet().eval()
    m.load_state_dict(torch.load(path, weights_only=True))
    pk, yk = [], []
    t = time.time()
    with torch.no_grad(), torch.autocast("cpu", torch.bfloat16):
        for k in range(4):
            q, z = dihedral(X, y, k)
            pk.append(m(torch.from_numpy(q[..., ::-1].copy()).permute(0, 3, 1, 2).float()).float().softmax(1))
            yk.append(z)
    ms = (time.time() - t) / (4 * len(X)) * 1000
    dec = lambda p, m=m: [v.numpy() for v in m.head.decode(p.clamp_min(1e-9).log())]
    yaw, conf = dec(sum(_bins_to_canonical(p, k) for k, p in enumerate(pk)) / 4)
    c = conf >= 0.6
    r = res[name] = dict(latency_ms=ms, reel_1passe=summary(np.concatenate([dec(p)[0] for p in pk]), np.concatenate(yk)),
                         reel_4rot=summary(yaw, y), couverture=float(c.mean()), reel_4rot_conf06=summary(yaw[c], y[c]))
    q = r["reel_4rot"]
    print(f"{name} {ms:.1f} ms/im | réel n={q['n']} med {q['med']:.1f} MAE {q['mae']:.1f} <=10° {q['acc10']:.2f} flip {q['flip']:.2f} "
          f"axe med {q['axis_med']:.1f} | conf {c.mean():.0%} flip {r['reel_4rot_conf06']['flip']:.2f}")
json.dump(res, open(out, "w"), indent=1)
