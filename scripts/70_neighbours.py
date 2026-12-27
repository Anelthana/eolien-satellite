"""Chercher un défaut en comparant chaque machine à ses voisines du même jour, au lieu du parc entier (docs/protocole_solutions.md, critère 16).

Deux voisines sont soufflées par presque le même vent : une partie de leur écart au parc est commune, et n'apprend rien sur leur réglage. On la prédit d'après les autres machines
lues ce jour-là (krigeage : les plus proches comptent le plus, et le vent peut tourner régulièrement d'un bout à l'autre du parc), puis on la retire.
Réglé sur les parcs CBERS-4A des essais 6 et 7, jugé sur les photos annuelles de l'essai 8. **Critère manqué : pas de gain.** Ce n'est pas dans l'outil livré.
Défaut trouvé après coup : quand toutes les machines sauf une sont sur une même droite, la pente du vent en travers est inconnue, et la prédiction de cette machine peut valoir des
milliers de degrés (27 écarts sur 14 668). La version corrigée renonce alors à la pente. Elle ne gagne rien non plus : « apres_coup » dans le bilan.

    python scripts/70_neighbours.py   # sans image -> results/voisines_bilan.json
"""
import importlib.util
import json
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from eolien import offsets

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "results" / "voisines_bilan.json"
SLOPE = 0.2  # par km : ce que deux machines cessent de partager en s'éloignant, rapporté à ce que chacune a de propre
LEAST, TILTED = 5, 8  # machines lues le même jour : pour prédire, et pour laisser le vent tourner d'un bout à l'autre du parc
CLIP, HUBER = 25.0, 1.5  # écart le plus grand prêté à une voisine (°) ; au-delà de tant d'écarts-types, une date compte moins
LASTING = 2.7  # écart durable d'une machine sans défaut connu, voisines retirées (écart-type, °)
DATES, ALERTS, DEFECTS = 10, 0.05, (5, 10, 15)  # dates utiles ; part des machines signalées sans défaut ajouté, la même pour chaque méthode ; défauts ajoutés


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def alone(xy, gaps, least=0.0):
    """Écart de chaque machine (machines x dates) moins celui que les autres machines du même jour annoncent à cet endroit. ``xy`` en km.

    ``least`` : en dessous, la pente est jugée impossible à connaître sans cette machine, et n'est pas utilisée pour elle (0 : la règle figée avant l'essai 8)."""
    apart, out = np.hypot(*(xy[:, None] - xy[None]).transpose(2, 0, 1)), np.full(gaps.shape, np.nan)
    for t in range(gaps.shape[1]):
        k = np.flatnonzero(np.isfinite(gaps[:, t]))
        n = len(k)
        if n < LEAST:
            continue
        v, flat = np.clip(gaps[k, t], -CLIP, CLIP), np.ones((n, 1))

        def without(trend):  # chaque machine prédite sans elle-même
            p = trend.shape[1]
            Q = np.linalg.pinv(np.block([[np.eye(n) - SLOPE * apart[np.ix_(k, k)], trend], [trend.T, np.zeros((p, p))]]))[:n, :n]  # noqa: B023
            return Q @ v / np.diag(Q), np.diag(Q)  # noqa: B023
        left = without(flat)[0] if n < TILTED or least else None
        if n >= TILTED:
            tilted, sure = without(np.c_[flat, xy[k] - xy[k].mean(0)])
            left = np.where(sure >= least, tilted, left) if least else tilted
        out[k, t] = gaps[k, t] - v + left
    return out


def scatter(tables):
    """Dispersion d'une date à l'autre, commune à toutes les machines."""
    left = [v - np.nanmean(v, 1, keepdims=True) for g in tables if len(v := g[np.isfinite(g).sum(1) > 1])]
    return float(np.sqrt(sum(np.nansum(v**2) for v in left) / sum(np.isfinite(v).sum() - len(v) for v in left)))


def steady(v, sigma):
    """Moyenne où une date très à part compte moins."""
    m = np.median(v)
    for _ in range(20):
        w = np.minimum(1, HUBER * sigma / np.maximum(np.abs(v - m), 1e-6))
        m = (w * v).sum() / w.sum()
    return float(m)


def lasting(v, sigma, close):
    """(écart durable, netteté) d'une machine. ``close`` : contre ses voisines ; sinon, comme « eolien offsets »."""
    if len(v) < offsets.MIN_DATES:
        return 0.0, 0.0
    m = steady(v, sigma) if close else float(np.mean(v))
    return m, abs(m) / float(np.sqrt((LASTING if close else 0.0) ** 2 + sigma**2 / len(v)))


def plane(w, xy, gaps):
    """Le premier garde-fou de 65_without_operator.py : virage durable du vent retiré, s'il est net."""
    some, bend = np.flatnonzero(np.isfinite(gaps).sum(1) >= offsets.MIN_DATES), np.zeros(len(xy))
    if len(some):
        bend[some] = w.turn(xy[some], np.nanmean(gaps[some], 1))
    return gaps - bend[:, None]


def sharpness(farms, tables, close):
    """Netteté de chaque machine à ``DATES`` dates ou plus, sans défaut ajouté puis avec chacun : {défaut: une valeur par machine}, et le parc de chaque machine."""
    sigma, size = scatter(tables), [s * d for d in DEFECTS for s in (1, -1)]
    out, who = {d: [] for d in (0, *size)}, []
    for f, ((_, gaps), g) in enumerate(zip(farms, tables)):
        for i in np.flatnonzero(np.isfinite(gaps).sum(1) >= DATES):
            who.append(f)
            for d in out:
                v = np.where(np.abs(gaps[i] + d) <= offsets.MAX_DEVIATION, g[i] + d, np.nan)
                out[d].append(lasting(v[np.isfinite(v)], sigma, close)[1])
    return {d: np.array(v) for d, v in out.items()}, np.array(who)


def found(sharp, some=slice(None)):
    """Part des défauts ajoutés signalés, quand le seuil signale ``ALERTS`` des machines sans défaut ajouté."""
    least = np.quantile(sharp[0][some], 1 - ALERTS)
    return np.array([np.mean([(sharp[s * d][some] > least).mean() for s in (1, -1)]) for d in DEFECTS])


def together(farms):
    """Ce que deux machines partagent le même jour, selon leur distance : part de la variance de l'écart au parc."""
    edges, total, n = (0, 0.35, 0.75, 1.5, 2.5), np.zeros(5), np.zeros(5)
    for xy, gaps in farms:
        ok, apart = np.isfinite(gaps), np.hypot(*(xy[:, None] - xy[None]).transpose(2, 0, 1))
        z = np.where(ok, gaps, 0)
        both, same = ok.astype(float) @ ok.T, z @ z.T
        for b in range(5):
            q = np.eye(len(xy), dtype=bool) if b == 0 else (apart > max(edges[b - 1], 1e-6)) & (apart <= edges[b])
            total[b], n[b] = total[b] + same[q].sum(), n[b] + both[q].sum()
    share = total / n
    return dict(ecart_type=round(float(np.sqrt(share[0])), 1), part_commune={f"moins de {k} km" if b == 1 else f"{edges[b - 1]} à {k} km": round(float(share[b] / share[0]), 2) for b, k in enumerate(edges) if b})


def chance(z):
    """Risque qu'une machine sans défaut soit aussi à part."""
    return 2 * (1 - NormalDist().cdf(float(z)))


def strict(farms, names, tables, sharp):
    """Règle complète : 5 % de fausses alertes au plus parmi les alertes, l'écart durable ordinaire étant compté comme du hasard. Renvoie les machines signalées, et la part des
    défauts ajoutés qu'elle signale."""
    sigma, rows = scatter(tables), []
    for name, (_, gaps), g in zip(names, farms, tables):
        for i in np.flatnonzero(np.isfinite(gaps).sum(1) >= offsets.MIN_DATES):
            m, z = lasting(g[i][np.isfinite(g[i])], sigma, True)
            rows.append(dict(machine=name[i], dates=int(np.isfinite(g[i]).sum()), ecart=round(m, 1), hasard=chance(z)))
    rows.sort(key=lambda r: r["hasard"])
    last = max((k for k, r in enumerate(rows, 1) if r["hasard"] <= offsets.LEVEL * k / len(rows)), default=0)
    seen = {str(d): round(float(np.mean([chance(z) <= offsets.LEVEL * (last + 1) / len(rows) for s in (1, -1) for z in sharp[s * d]])), 2) for d in DEFECTS}
    return dict(machines_jugees=len(rows), signalees=[r | dict(hasard=float(f"{r['hasard']:.2g}")) for r in rows[:last]], defauts_signales=seen)


def trial(d, w, yearly, draws=2000):
    """Les trois méthodes sur les mêmes lectures ``d`` (celles que garde « eolien offsets »)."""
    farms, names = [], []
    for _, g in d.groupby("parc"):
        ids, _, gaps, _ = yearly.table(g)
        first = g.drop_duplicates("m").set_index("m").loc[ids]
        farms.append((np.c_[first.lon * np.cos(np.radians(first.lat.mean())), first.lat] * 111, gaps))
        names.append([f"{c} n° {n}" for c, n in zip(first.case, first.numero)])
    tables = dict(commande_livree=([g for _, g in farms], False), virage_retire=([plane(w, *f) for f in farms], False), voisines=([alone(*f) for f in farms], True))
    sharp, out = {}, dict(parcs=len(farms), le_meme_jour=together(farms))
    for name, (t, close) in tables.items():
        sharp[name], who = sharpness(farms, t, close)
        out[name] = dict(d_une_date_a_l_autre=round(scatter(t), 1), defauts_vus=dict(zip(map(str, DEFECTS), found(sharp[name]).round(2).tolist())))
    out["machines"], members = len(who), [np.flatnonzero(who == f) for f in np.unique(who)]
    rng, gain = np.random.default_rng(0), {k: [] for k in ("commande_livree", "virage_retire")}
    for _ in range(draws):  # parcs tirés au sort
        some = np.concatenate([members[k] for k in rng.integers(len(members), size=len(members))])
        best = found(sharp["voisines"], some)
        for k, v in gain.items():
            v.append(best - found(sharp[k], some))
    out["gain_des_voisines"] = {k: {str(d): dict(gain=round(float(found(sharp["voisines"])[j] - found(sharp[k])[j]), 2), intervalle_95=[round(float(q), 2) for q in np.quantile(np.array(v)[:, j], (0.025, 0.975))]) for j, d in enumerate(DEFECTS)} for k, v in gain.items()}
    out["regle_stricte"] = strict(farms, names, tables["voisines"][0], sharp["voisines"])
    safe = [alone(*f, 0.3) for f in farms]  # après coup, une fois le défaut du calcul trouvé
    sharp["corrigee"], tries = sharpness(farms, safe, True)[0], []
    for _ in range(draws):
        some = np.concatenate([members[k] for k in rng.integers(len(members), size=len(members))])
        tries.append(found(sharp["corrigee"], some) - found(sharp["commande_livree"], some))
    out["apres_coup"] = dict(d_une_date_a_l_autre=round(scatter(safe), 1), defauts_vus=dict(zip(map(str, DEFECTS), found(sharp["corrigee"]).round(2).tolist())),
                             gain_sur_la_commande_livree={str(d): dict(gain=round(float(found(sharp["corrigee"])[j] - found(sharp["commande_livree"])[j]), 2), intervalle_95=[round(float(q), 2) for q in np.quantile(np.array(tries)[:, j], (0.025, 0.975))]) for j, d in enumerate(DEFECTS)},
                             regle_stricte=strict(farms, names, safe, sharp["corrigee"]))
    return out


def bilan(draws=2000):
    yearly, w = sibling("67_yearly_photos"), sibling("65_without_operator")
    c = w.sibling("63_cbers")
    south = w.whole_farms(c, pd.concat([pd.read_csv(c.READINGS), pd.read_csv(c.OTHERS)], ignore_index=True))
    out = dict(reglage_cbers=trial(yearly.usable(south), w, yearly, draws))
    if yearly.READINGS.exists():
        d = yearly.dated(pd.read_csv(yearly.READINGS))
        out["examen_photos_annuelles"] = trial(yearly.usable(d.assign(case=d.parc, numero=d.m)), w, yearly, draws)
    return out


if __name__ == "__main__":
    B = bilan()
    REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps(B, indent=1, ensure_ascii=False))
