"""Calibre les intervalles puis évalue la chaîne de production (ONNX), étage par étage.

Calibration : vignettes satellite « dev » + 41 vignettes aériennes de test, jamais apprises.
Test : vignettes satellite « test », regardées une seule fois, à la fin (``--final``).
"""
import argparse
import json

import cv2
import numpy as np
import pandas as pd

from eolien.angles import summary
from eolien.engine import Engine
from eolien.fusion import Interval, diff, resolve, wind_prior

ap = argparse.ArgumentParser()
ap.add_argument("--models", default="src/eolien/weights")
ap.add_argument("--sat", default="data/real_labels_satellite.csv")
ap.add_argument("--sat-chips", required=True)
ap.add_argument("--air", default="data/real_labels_test.csv")
ap.add_argument("--air-chips", required=True)
ap.add_argument("--wind", help="CSV event, catalog, wind_from, wind_speed")
ap.add_argument("--calibrate", action="store_true")
ap.add_argument("--final", action="store_true")
ap.add_argument("--out", required=True)
a = ap.parse_args()
e = Engine(a.models)


def short(s):
    return {k: round(float(s[k]), 3) for k in ("med", "mae", "acc5", "acc10", "flip", "axis_med")} | {"n": int(len(s) and s.get("n", 0))}


def score(yaw, true):
    return short(summary(np.asarray(yaw), np.asarray(true)) | {"n": len(true)})


def load(csv, chips, split=None):
    d = pd.read_csv(csv, dtype={"catalog": str})
    d = d[d.split == split] if split else d
    d = d[d.status == "ok"].reset_index(drop=True)
    return d, [cv2.imread(f"{chips}/{f}") for f in d.file]


def run(d, ims):
    r = e.predict(ims, 0.25)
    d["pred"], d["conf"], d["presence"] = r["yaw"], r["conf"], r["presence"]
    h = d[["hx", "hy"]].values if "hx" in d else d[["nose_x", "nose_y"]].values
    d["hub_err_m"] = np.hypot(*(r["hub"] - h).T) * 0.25
    d["err"] = np.abs(diff(d.pred, d.yaw))
    d["err_axis"] = np.minimum(d.err, 180 - d.err)  # le sens est jugé à part, par p_front
    return r["probs"]


res = {}
dev, I = load(a.sat, a.sat_chips, "dev")
air, J = load(a.air, a.air_chips)
Pd = run(dev, I)
run(air, J)
res["aerien_41"] = score(air.pred, air.yaw)
res["satellite_dev"] = score(dev.pred, dev.yaw)
cal = pd.concat([dev, air])
iv = Interval.fit(cal.conf, cal.err_axis)
if a.calibrate:
    json.dump(dict(conf_edges=iv.edges.round(4).tolist(), half_width_90=iv.width.round(1).tolist(), n=len(cal),
                   source="satellite dev + aérien test, erreur d'axe (modulo 180)",
                   monitor=dict(sans_eolienne=[0, 0.25], a_verifier=[0, 0.4], confiance_mediane=[0.8, 1], sens_corrige=[0, 0.1])), open(f"{a.models}/calibration.json", "w"), indent=1, ensure_ascii=False)
res["calibration"] = dict(seuils=iv.edges.round(3).tolist(), demi_largeur_90=iv.width.round(1).tolist(), n=len(cal))
sets = [("dev", dev, Pd)]
if a.final:
    te, K = load(a.sat, a.sat_chips, "test")
    sets.append(("test", te, run(te, K)))
W = pd.read_csv(a.wind, dtype={"catalog": str}).set_index("catalog") if a.wind else None
for name, d, P in sets:
    k = d.conf >= 0.6
    r = dict(tout=score(d.pred, d.yaw), confiance_06=score(d.pred[k], d.yaw[k]) | {"part": round(float(k.mean()), 3)},
             moyeu_med_m=round(float(d.hub_err_m.median()), 2), moyeu_sous_5m=round(float((d.hub_err_m < 5).mean()), 3),
             presence=round(float((d.presence > 0.5).mean()), 3), couverture_axe_90=round(float((d.err_axis <= iv(d.conf)).mean()), 3))
    for ctx in ("parc", "parc_et_vent"):
        d[ctx], d["p_" + ctx], d["t_" + ctx] = d.pred, 1.0, False
        for c, j in d.groupby("catalog").groups.items():
            w = wind_prior(W.wind_from[c], W.wind_speed[c]) if W is not None and ctx != "parc" else None
            q = resolve(P[j], d.pred[j], w)
            d.loc[j, ctx], d.loc[j, "p_" + ctx], d.loc[j, "t_" + ctx] = q["yaw"], q["p_sense"], q["turned"]
        z = k & (d["p_" + ctx] >= 0.9)
        r[ctx] = dict(tout=score(d[ctx], d.yaw), retournees=int(d["t_" + ctx].sum()),
                      accepte=score(d[ctx][z], d.yaw[z]) | {"part": round(float(z.mean()), 3)})
    r["par_prise"] = {f"{x[0][:12]} {x[1]}": score(g.pred, g.yaw) for x, g in d.groupby(["event", "catalog"])}
    res["satellite_" + name] = r
    d.drop(columns=["lon", "lat"]).round(3).to_csv(f"{a.out}_{name}.csv", index=False)
json.dump(res, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
for k, v in res.items():
    if isinstance(v, dict) and "tout" in v:
        for q, u in v.items():
            print(k, q, u)
    else:
        print(k, v)
