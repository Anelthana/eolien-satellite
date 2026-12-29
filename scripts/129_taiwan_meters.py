"""Taïwan : le compteur désigne une éolienne qui produit moins à heures égales, l'image dit si elle était de travers (docs/protocole_solutions.md, essai 54).

    pip install pandas
    python scripts/129_taiwan_meters.py designer --production 001.csv    # -> results/taiwan_mois.csv.gz, results/taiwan_episodes.csv

Production : 台灣電力公司風機發電量及發電時數統計表, https://data.gov.tw/dataset/29961 (Open Government Data License, version 1.0).
Modèles : 台灣電力公司再生能源各場址資料, https://data.gov.tw/dataset/17141.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MONTHS, FOUND = ROOT / "results" / "taiwan_mois.csv.gz", ROOT / "results" / "taiwan_episodes.csv"
# parc -> séries de machines du même modèle et de la même hauteur (numéros compris)
SERIES = {"Shimen": [(1, 6)], "Linkou": [(4, 6)], "Luzhu": [(1, 8)], "Guanyuan": [(1, 20)], "Datan": [(4, 5, 8)], "Hsinchu": [(1, 6)], "Taichung Harbor": [(5, 18), (1, 3)],
          "Changgong": [(1, 31), (32, 35), (36, 40)], "Wanggong": [(1, 10)], "Yongxing": [(1, 4)], "Mailiao": [(1, 23)], "Taixi": [(1, 4)], "Sihu": [(1, 14)], "Hengchun": [(1, 3)], "Huxi": [(1, 6)], "Zhongtun": [(1, 8)], "Longmen": [(2, 5, 6)]}
PEERS, HOURS = 2, 0.8  # sœurs qu'il faut ce mois-là ; heures de marche, part de celles des sœurs
SPAN, DROP, SURE = 6, 0.07, 4  # mois utiles de suite ; perte médiane sur ces mois ; et tant de fois le bruit propre à la machine


def series(farm, number):
    for k, groups in SERIES.items():
        if k in farm:
            for g in groups:
                if (g[0] <= number <= g[1]) if len(g) == 2 else number in g:
                    return f"{k} {g[0]}-{g[-1]}"
    return None


def load(path):
    d = pd.read_csv(path, encoding="utf-8-sig")
    d.columns = ["an", "mois", "comte", "code", "parc", "numero", "kw", "kwh", "heures", "arret"]
    d["numero"] = d.numero.str.extract(r"(\d+)").astype(int)
    d["serie"] = [series(p, n) for p, n in zip(d.parc, d.numero, strict=True)]
    for c in ("kwh", "heures"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d.serie.notna()].drop_duplicates(["serie", "numero", "an", "mois"])
    d["t"] = d.an * 12 + d.mois - 1
    return d


def share(d):
    """Production d'une machine face à la médiane de ses sœurs, les mois où elle a tourné comme elles, puis face à sa propre habitude."""
    out = []
    for s, g in d.groupby("serie"):
        e, h = (g.pivot(index="t", columns="numero", values=c) for c in ("kwh", "heures"))
        for n in e:
            o = [c for c in e if c != n]
            oh = h[o].median(axis=1)
            ok = h[o].ge(HOURS * oh, axis=0) & e[o].gt(0)
            ref = e[o].where(ok)
            r = (e[n] / ref.median(axis=1)).where((ok.sum(axis=1) >= PEERS) & (h[n] >= HOURS * oh) & (e[n] > 0))
            r = r / r.median()
            out.append(pd.DataFrame(dict(serie=s, numero=n, t=r.index, part=r.round(4).to_numpy())))
    return pd.concat(out).dropna()


def episodes(m):
    """Suites de six mois utiles ou plus où chaque fenêtre de six mois perd 7 % ou plus en médiane, et quatre fois ce que le bruit de la machine expliquerait."""
    out = []
    for (s, n), g in m.sort_values("t").groupby(["serie", "numero"]):
        p, t = g.part.to_numpy(), g.t.to_numpy()
        if len(p) < 2 * SPAN:
            continue
        noise = 1.48 * np.median(np.abs(np.diff(p))) / 2 ** 0.5  # d'un mois au suivant : un épisode n'y pèse pas
        need = max(DROP, SURE * 1.25 * noise / SPAN ** 0.5)
        low = np.zeros(len(p), bool)
        for i in range(len(p) - SPAN + 1):
            if np.median(p[i:i + SPAN]) <= 1 - need:
                low[i:i + SPAN] = True
        edge = np.flatnonzero(np.diff(np.r_[False, low, False]))
        for a, b in zip(edge[::2], edge[1::2] - 1, strict=True):
            out.append(dict(serie=s, numero=n, debut=f"{t[a] // 12}-{t[a] % 12 + 1:02d}", fin=f"{t[b] // 12}-{t[b] % 12 + 1:02d}", mois=int(b - a + 1), perte=round(float(1 - np.median(p[a:b + 1])), 3), avant_apres=round(float(np.median(p[~low])), 3) if (~low).any() else None))
    return pd.DataFrame(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("designer",))
    p.add_argument("--production", type=Path)
    a = p.parse_args()
    m = share(load(a.production))
    m.to_csv(MONTHS, index=False)
    e = episodes(m)
    e.to_csv(FOUND, index=False)
    print(m.groupby(["serie", "numero"]).ngroups, "machines,", len(m), "mois utiles, dispersion mensuelle", round(float((m.part - 1).abs().median() * 1.48), 3))
    print(e.to_string())


if __name__ == "__main__":
    main()
