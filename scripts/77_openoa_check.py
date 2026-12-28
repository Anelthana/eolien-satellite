"""Contre-épreuve de scripts/76_vane_power.py par un outil public, sans rien y changer : la mesure du désalignement d'OpenOA (NREL, licence BSD), sur son propre exemple, La Haute Borne 2014-2015.

    python -m venv oa && oa/bin/pip install openoa==3.3.1        # un environnement à part : beaucoup de dépendances
    # l'exemple est dans l'archive source : https://pypi.org/project/openoa/3.3.1/#files, dossier examples
    oa/bin/python scripts/77_openoa_check.py openoa-3.3.1/examples   -> results/haute_borne_openoa.json

L'exemple publié mêle deux époques, avant et après l'automne 2014. Ici, elles sont séparées.
"""
import json
import logging
import sys
import warnings
from pathlib import Path

PERIODS = {"2014-2015, comme dans l'exemple publié": ("2014-01-01", "2016-01-01"), "avant le 10 octobre 2014": ("2014-01-01", "2014-10-10"),
           "du 9 juin au 31 octobre 2014": ("2014-06-09", "2014-11-01"), "depuis décembre 2014": ("2014-12-01", "2016-01-01")}


def main(examples):
    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    sys.path.insert(0, examples)
    import matplotlib
    import numpy as np
    matplotlib.use("Agg")
    import project_ENGIE
    from openoa.analysis.yaw_misalignment import StaticYawMisalignment
    plant = project_ENGIE.prepare(f"{examples}/data/la_haute_borne")
    plant.analysis_type.append("StaticYawMisalignment")
    plant.validate()
    every, out = plant.scada.copy(), {}
    t = every.index.get_level_values(0)
    for name, (a, b) in PERIODS.items():
        plant.scada = every[(t >= a) & (t < b)]
        np.random.seed(0)  # noqa: NPY002 - c'est le générateur dont OpenOA se sert
        y = StaticYawMisalignment(plant=plant, turbine_ids=None, UQ=True)
        y.run(num_sim=60, ws_bins=[4.0, 5.0, 6.0, 7.0], ws_bin_width=1.0, vane_bin_width=1.0, min_vane_bin_count=20, max_abs_vane_angle=20.0, pitch_thresh=0.5, max_power_filter=(0.92, 0.98), power_bin_mad_thresh=(4.0, 10.0))
        own = {k: dict(defaut=round(float(y.yaw_misalignment_avg[i]), 1), intervalle_95=[round(float(v), 1) for v in y.yaw_misalignment_95ci[i]]) for i, k in enumerate(y.turbine_ids)}
        out[name] = dict(debut=a, avant=b, vitesses_ms=[4, 5, 6, 7], moyenne=round(float(y.yaw_misalignment_avg.mean()), 1), machines=own)
        print(name, out[name]["moyenne"], flush=True)
    path = Path(__file__).resolve().parents[1] / "results/haute_borne_openoa.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
