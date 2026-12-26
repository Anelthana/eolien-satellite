"""Intervalles des lectures où machine et ombre concordent, sans annotation : les deux lectures jugent l'une l'autre.

Machine et ombre sont lues par des réseaux différents, sur des pixels différents : leurs erreurs sont indépendantes, et la variance de
leur écart est la somme de leurs deux variances. La lecture réunie étant au moins aussi bonne que la meilleure des deux, son erreur ne
dépasse pas l'écart divisé par racine de 2 : c'est une borne prudente. À contrôler ensuite sur des images annotées.
Cet écart ne dit rien d'une erreur commune aux deux lectures (calage de l'image, position du soleil) : ``--common`` l'ajoute en quadrature.
Au-delà de 30° d'écart, l'une des deux est fausse et l'autre porte seule le résultat : la table des lectures seules s'applique.

``--lectures`` : fichiers CSV écrits par ``eolien run`` sur des parcs de réglage. Écrit ``with_shadow`` dans calibration.json.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.engine import MODELS
from eolien.fusion import Interval, diff
from eolien.pipeline import Settings

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--lectures", type=Path, nargs="+", required=True, help="dossiers des CSV")
ap.add_argument("--common", type=float, default=4.0, help="erreur commune, en degrés ; 4 : la plus petite qui couvre 90 % des lectures Maxar annotées")
ap.add_argument("--models", type=Path, default=MODELS)
a = ap.parse_args()
D = pd.concat([pd.read_csv(f).assign(scn=f.stem) for d in a.lectures for f in sorted(d.glob("*.csv"))], ignore_index=True)
gap = np.abs(diff(D.machine_yaw_deg, D.shadow_yaw_deg))
k = (D.status == "ok") & (D.read_from == "machine+ombre") & (gap <= Settings.shadow_gap)
D, gap = D[k], gap[k]
iv = Interval.fit(D.confidence, gap / np.sqrt(2), n_groups=5)
got = dict(conf_edges=iv.edges.round(4).tolist(), half_width_90=np.hypot(iv.width, a.common).round(1).tolist(), common_error=a.common, n=len(D),
           source=f"écart entre machine et ombre sur {len(D)} lectures concordantes de {D.scn.nunique()} scènes de réglage, divisé par racine de 2 ; plus {a.common:g}° d'erreur commune aux deux lectures, ajoutés en quadrature")
f = a.models / "calibration.json"
f.write_text(json.dumps(json.loads(f.read_text()) | dict(with_shadow=got), indent=1, ensure_ascii=False))
print(got, "écart médian", round(float(gap.median()), 1))
