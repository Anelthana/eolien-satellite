"""Surveillance en exploitation : la distribution des sorties a-t-elle dérivé de la référence ?

Usage : ``python -m eolien.monitor resultats/*.geojson``. Code retour 1 si une alerte est levée, 2 si la commande n'a pas pu faire son travail,
pour la brancher dans un ordonnanceur.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from .engine import MODELS


def summarize(files):
    p = [f["properties"] for g in files for f in json.loads(Path(g).read_text(encoding="utf-8"))["features"]]
    # une position au sol invisible est « à vérifier », mais rien n'y a été lu
    seen = [q for q in p if q["status"] in ("ok", "review") and q["confidence"] is not None]
    veiled = [q for q in p if q["status"] == "review" and q["confidence"] is None]
    inside = [q for q in p if q["status"] not in ("outside", "invalid") and q not in veiled]
    sought = [q for q in seen if q.get("shadow_presence") is not None]
    n = max(len(seen), 1)
    return dict(eoliennes=len(p), lues=len(seen), positions_invalides=sum(q["status"] == "invalid" for q in p), sol_invisible=len(veiled), sans_eolienne=round(1 - len(seen) / len(inside), 3) if inside else None,
                a_verifier=round(sum(q["status"] == "review" for q in seen) / n, 3),
                confiance_mediane=round(float(np.median([q["confidence"] for q in seen])), 3) if seen else None,
                sans_ombre=round(sum(q["shadow_yaw_deg"] is None for q in sought) / len(sought), 3) if sought else None,
                sens_corrige=round(sum(bool(q["sense_from_context"]) for q in seen) / n, 3))


def alerts(s, ref):
    """``ref`` : bornes acceptables, clé -> [min, max]."""
    return [f"{k} = {s[k]} hors de [{lo}, {hi}]" for k, (lo, hi) in ref.items() if s.get(k) is not None and not lo <= s[k] <= hi]


def main(files):
    try:
        if not files:
            raise ValueError("usage : python -m eolien.monitor fichier.geojson ...")
        s = summarize(files)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"eolien.monitor : rien n'est surveillé : {type(e).__name__} {e}", file=sys.stderr)
        return 2
    al = alerts(s, json.loads((MODELS / "calibration.json").read_text()).get("monitor", {}))
    print(json.dumps(s | dict(alertes=al), ensure_ascii=False, indent=1))
    return 1 if al else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
