"""Exporte les quatre réseaux (machine et ombre, deux étages chacun) en ONNX et vérifie l'égalité numérique avec PyTorch."""
import argparse
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch

from eolien.model import HubNet, YawNet

ap = argparse.ArgumentParser()
ap.add_argument("--src", default="models", help="dossier des poids PyTorch : hub.pt, yaw.pt, shadow_hub.pt, shadow_yaw.pt")
ap.add_argument("--only", nargs="+", default=["hub", "yaw", "shadow_hub", "shadow_yaw"])
ap.add_argument("--out", default="src/eolien/weights")
a = ap.parse_args()
for name in a.only:
    net, n = (HubNet(), 160) if name.endswith("hub") else (YawNet(), 128)
    net.load_state_dict(torch.load(f"{a.src}/{name}.pt", map_location="cpu", weights_only=True))
    net.eval()
    x, f = torch.rand(3, 3, n, n) * 255, Path(a.out) / f"{name}.onnx"
    torch.onnx.export(net, (x,), str(f), input_names=["x"], output_names=["z"], dynamo=False,
                      dynamic_axes={"x": {0: "n"}, "z": {0: "n"}}, opset_version=17)
    with torch.no_grad():
        p = net(x).numpy()
    q = ort.InferenceSession(str(f), providers=["CPUExecutionProvider"]).run(None, {"x": x.numpy()})[0]
    print(name, f"{f.stat().st_size / 1e6:.1f} Mo, écart max {np.abs(p - q).max():.1e}")
    assert np.abs(p - q).max() < 1e-2
