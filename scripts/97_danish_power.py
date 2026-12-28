"""Production mensuelle publique des éoliennes danoises : lesquelles se mettent d'un coup à produire plus, ou moins, que leurs voisines ? (docs/protocole_solutions.md, essai 27).

    python scripts/97_danish_power.py --data vinddata.xlsx    # -> results/danemark_sauts.csv et results/danemark_bilan.json ; demande python-calamine

Données : Energistyrelsen, « Vinddata », https://ens.dk/analyser-og-statistik/data-oversigt-over-energisektoren (non redistribuées ici).
"""
import argparse
import json
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KW, MONTHS, NEAR, SIZE = 500, 40, 700, 4  # puissance (kW) ; mois mesurés ; distance de proche en proche (m) ; machines d'un groupe
SIDE, LEAST, LEVEL = 10, 0.04, 0.05  # mois de chaque côté du saut ; saut retenu (4 %) ; fausses découvertes admises
BLOCK, DRAWS = 6, 2000  # hasard imité par blocs de six mois


def number(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "."), errors="coerce")


def load(path):
    """Machines comparables, leur groupe, et leur production (machines, mois) en kWh."""
    d = pd.read_excel(path, engine="calamine", header=None)
    head, d = [str(x).strip() for x in d.iloc[2]], d.iloc[3:]
    months = [i for i, c in enumerate(head) if c[:2] == "20"]
    out = pd.DataFrame(dict(gsrn=d.iloc[:, 0].astype(str), kw=number(d.iloc[:, 4]), rotor=number(d.iloc[:, 5]), moyeu=number(d.iloc[:, 6]), modele=d.iloc[:, 7].astype(str) + " " + d.iloc[:, 8].astype(str), x=number(d.iloc[:, 13]), y=number(d.iloc[:, 14])))
    power = np.stack([number(d.iloc[:, i]) for i in months], 1)
    keep = (d.iloc[:, 3].isna() & (out.kw >= KW) & out.x.notna()).to_numpy() & (np.isfinite(power).sum(1) >= MONTHS)
    out, power = out[keep].reset_index(drop=True), power[keep]
    kind, group, n = (out.modele + out.kw.astype(str)).to_numpy(), np.full(len(out), -1), 0
    for i in range(len(out)):
        if group[i] < 0:
            group[i], todo = n, deque([i])
            while todo:
                k = todo.popleft()
                for j in np.flatnonzero((group < 0) & (kind == kind[k]) & (np.hypot(out.x - out.x[k], out.y - out.y[k]) < NEAR)):
                    group[j] = n
                    todo.append(j)
            n += 1
    out["groupe"] = group
    big = out.groupby("groupe").kw.transform("size") >= SIZE
    return out[big].reset_index(drop=True), power[big.to_numpy()], [head[i] for i in months]


def against(power, group):
    """Logarithme de la production de chaque machine face à la médiane des autres de son groupe. Les mois de panne (moins de 60 % des autres) sont écartés."""
    out = np.full(power.shape, np.nan)
    v = np.where(power > 0, power, np.nan)
    for g in np.unique(group):
        k = np.flatnonzero(group == g)
        for i in k:
            rest = v[k[k != i]]
            enough = np.isfinite(rest).sum(0) >= 3
            out[i, enough] = np.log(v[i, enough] / np.nanmedian(rest[:, enough], 0))
    usual = np.nanmedian(out, 1, keepdims=True)
    return np.where(out - usual < np.log(0.6), np.nan, out)


def best(R, basis):
    """Meilleur saut de chaque série, saison déduite. ``R`` (séries, mois) : (rang du mois, saut, score)."""
    flat = R - (R @ basis) @ basis.T
    n, found = R.shape[1], (np.zeros(len(R), int), np.zeros(len(R)), np.zeros(len(R)))
    total = (flat ** 2).sum(1)
    for at in range(SIDE, n - SIDE + 1):
        s = np.r_[np.zeros(at), np.ones(n - at)]
        s = s - basis @ (basis.T @ s)
        jump = flat @ s / (s @ s)
        left = np.maximum(total - jump ** 2 * (s @ s), 1e-12) / (n - basis.shape[1] - 1)
        score = np.abs(jump) * np.sqrt((s @ s) / left)
        up = score > found[2]
        for old, new in zip(found, (np.full(len(R), at), jump, score), strict=True):
            old[up] = new[up]
    return found


def seasons(which):
    """Base orthonormée : une constante et deux ondes annuelles."""
    t = 2 * np.pi * np.asarray(which) / 12
    return np.linalg.qr(np.c_[np.ones(len(t)), np.cos(t), np.sin(t), np.cos(2 * t), np.sin(2 * t)])[0]


def one(r, rng, draws=DRAWS):
    """Saut d'une machine et son hasard : les restes, une fois le saut et la saison ôtés, retirés par blocs de six mois."""
    seen = np.flatnonzero(np.isfinite(r))
    if len(seen) < 3 * SIDE:
        return None
    r, basis = r[seen], seasons(seen)
    (at,), (jump,), (score,) = best(r[None], basis)
    s = np.c_[basis, np.r_[np.zeros(at), np.ones(len(r) - at)]]
    rest = r - s @ np.linalg.lstsq(s, r, rcond=None)[0]
    rest = rest * np.sqrt(len(r) / (len(r) - s.shape[1]))
    starts = rng.integers(len(r), size=(draws, len(r) // BLOCK + 1))
    fake = rest[(starts[..., None] + np.arange(BLOCK)).reshape(draws, -1)[:, :len(r)] % len(r)]
    return int(seen[at]), float(jump), float((1 + (best(fake, basis)[2] >= score).sum()) / (1 + draws))


def keep(p, jump):
    """Benjamini-Hochberg, puis un saut d'au moins 4 %."""
    order = np.sort(p)
    good = np.flatnonzero(order <= LEVEL * np.arange(1, len(p) + 1) / len(p))
    return (p <= (order[good[-1]] if len(good) else 0)) & (np.abs(jump) >= LEAST)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    a = ap.parse_args()
    m, power, months = load(a.data)
    r, rng = against(power, m.groupe.to_numpy()), np.random.default_rng(27)
    got = [one(v, rng) for v in r]
    ok = np.array([g is not None for g in got])
    m = m[ok].assign(mois=[months[g[0]] for g in got if g], saut=[round(float(np.expm1(g[1])), 4) for g in got if g], hasard=[round(g[2], 5) for g in got if g])
    m["retenu"] = keep(m.hasard.to_numpy(), m.saut.to_numpy())
    level = float(m.hasard[m.retenu].max()) if m.retenu.any() else LEVEL / len(m)
    power_of = {}
    for size in (0.03, 0.05, 0.08):  # un saut ajouté au milieu, sur les machines sans saut net
        calm = r[ok][(m.hasard > 0.2).to_numpy()]
        test = [one(v + np.where(np.arange(len(v)) >= len(v) // 2, np.log1p(size), 0), rng) for v in calm]
        power_of[str(int(size * 100))] = round(float(np.mean([q is not None and q[2] <= max(level, 1 / (1 + DRAWS)) and q[1] > 0 for q in test])), 2)
    m.sort_values(["hasard", "gsrn"]).to_csv(ROOT / "results/danemark_sauts.csv", index=False)
    out = dict(machines=len(m), groupes=int(m.groupe.nunique()), mois=[months[0], months[-1]], retenus=int(m.retenu.sum()), hausses=int((m.retenu & (m.saut > 0)).sum()), baisses=int((m.retenu & (m.saut < 0)).sum()), seuil=level, sauts_ajoutes_vus=power_of)
    (ROOT / "results/danemark_bilan.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
