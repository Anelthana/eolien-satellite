"""Azimut d'éoliennes à partir de vignettes nord en haut, centrées sur la machine.

    python scripts/predict.py --gsd 0.5 image1.png image2.tif

``--gsd`` est le pas de pixel en mètres. La vignette doit couvrir au moins 102 m.
"""
import argparse

import cv2

from eolien.infer import YawEstimator

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("images", nargs="+")
    ap.add_argument("--gsd", type=float, required=True)
    ap.add_argument("--weights", default="models/yaw_tiny.pt")
    ap.add_argument("--min-conf", type=float, default=0.6)
    a = ap.parse_args()
    est = YawEstimator(a.weights)
    for f in a.images:
        im = cv2.imread(f)
        if im is None:
            print(f"{f}\tillisible")
            continue
        if min(im.shape[:2]) * a.gsd < 102:
            print(f"{f}\tvignette trop petite ({min(im.shape[:2]) * a.gsd:.0f} m, il en faut 102)")
            continue
        r = est.predict([im], a.gsd)
        y, c = float(r["yaw"][0]), float(r["conf"][0])
        print(f"{f}\tazimut {y:.1f}°\tconfiance {c:.2f}{'' if c >= a.min_conf else '  <- à vérifier'}")
