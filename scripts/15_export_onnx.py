"""Exporte les quatre réseaux (machine et ombre, deux étages chacun) en ONNX et vérifie l'égalité numérique avec PyTorch.

Plusieurs dossiers ``--src`` : on exporte la moyenne de leurs poids. Elle n'a de sens qu'entre réseaux issus l'un de l'autre.
"""
import argparse
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch

from eolien.model import HubNet, YawNet



def load(name):
    """Poids du réseau ``name``, moyennés sur les dossiers ; les compteurs entiers viennent du dernier."""
    W = [torch.load(f"{d}/{name}.pt", map_location="cpu", weights_only=True) for d in a.src]
    return {k: sum(w[k] for w in W) / len(W) if v.is_floating_point() else v for k, v in W[-1].items()}


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--src", nargs="+", default=["models"], help="dossiers des poids PyTorch : hub.pt, yaw.pt, shadow_hub.pt, shadow_yaw.pt")
ap.add_argument("--only", nargs="+", default=["hub", "yaw", "shadow_hub", "shadow_yaw"])
ap.add_argument("--backbone", default="tiny", help="encodeur timm du réseau « yaw » de la machine")
ap.add_argument("--out", default="src/eolien/weights")
a = ap.parse_args()
for name in a.only:
    net, n = (HubNet(), 160) if name.endswith("hub") else (YawNet(a.backbone if name == "yaw" else "tiny"), 128)
    net.load_state_dict(load(name))
    net.eval()
    x, f = torch.rand(3, 3, n, n) * 255, Path(a.out) / f"{name}.onnx"
    torch.onnx.export(net, (x,), str(f), input_names=["x"], output_names=["z"], dynamo=False,
                      dynamic_axes={"x": {0: "n"}, "z": {0: "n"}}, opset_version=17)
    with torch.no_grad():
        p = net(x).numpy()
    q = ort.InferenceSession(str(f), providers=["CPUExecutionProvider"]).run(None, {"x": x.numpy()})[0]
    print(name, f"{f.stat().st_size / 1e6:.1f} Mo, écart max {np.abs(p - q).max():.1e}")
    assert np.abs(p - q).max() < 1e-2
