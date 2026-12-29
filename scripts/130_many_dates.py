"""Rangées d'éoliennes vues à des dizaines de dates : qui reste de travers, par plusieurs vents ? (docs/protocole_solutions.md, essai 55)

    pip install pandas
    python scripts/130_many_dates.py    # results/rangees_lectures.csv.gz -> results/rangees_bilan.json

Une ligne par machine et par date : serie, numero, lat, lon, date, lu, confiance.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
READINGS, REPORT = ROOT / "results" / "rangees_lectures.csv.gz", ROOT / "results" / "rangees_bilan.json"
CONF, NEAR, PEERS, CALM, STOPPED = 0.8, 1000, 3, 8, 45  # confiance ; m ; voisines ; désordre toléré entre voisines ; au-delà, une machine arrêtée
DATES, SPAN, MONTHS, SURE = 12, 8, 6, 5  # dates par machine ; dates de suite, et mois, d'une période ; et tant de fois le bruit propre à la machine
GAP, SIDE, SECTOR, APART = 8, 0.85, 5, 45  # ° en médiane ; part du même côté ; ° en médiane par vent ; ° entre deux vents
DRAWS = 200


def diff(a, b):
    return (np.asarray(a, float) - b + 180) % 360 - 180


def middle(a):
    """Direction médiane d'un paquet d'angles."""
    z = np.exp(1j * np.radians(a)).mean()
    m = np.degrees(np.angle(z))
    return (m + np.median(diff(a, m))) % 360


def gaps(r):
    """Écart de chaque machine à la médiane de ses voisines en marche, date par date ; les jours de désordre sont écartés."""
    out = []
    for (s, t), g in r[r.confiance >= CONF].groupby(["serie", "date"]):
        x, y, a = (g.lon * 111320 * np.cos(np.radians(g.lat))).to_numpy(), (g.lat * 110700).to_numpy(), g.lu.to_numpy()
        for i, n in enumerate(g.numero):
            k = (np.hypot(x - x[i], y - y[i]) <= NEAR) & (np.arange(len(a)) != i)
            if k.sum() < PEERS:
                continue
            w = middle(a[k])
            e = diff(a[k], w)
            e = e[np.abs(e) <= STOPPED]
            if len(e) < PEERS or 1.48 * np.median(np.abs(e)) > CALM:
                continue
            q = float(diff(a[i], w))
            if abs(q) <= STOPPED:
                out.append((s, n, t, q, w))
    return pd.DataFrame(out, columns=["serie", "numero", "date", "ecart", "vent"])


def spell(q, w, t):
    """La plus longue période de travers d'une machine, ou None."""
    noise = 1.48 * np.median(np.abs(np.diff(q))) / 2 ** 0.5  # d'une date à la suivante : un défaut durable n'y pèse pas
    for size in range(len(q), SPAN - 1, -1):
        for i in range(len(q) - size + 1):
            a, b, d = q[i:i + size], w[i:i + size], t[i:i + size]
            m = np.median(a)
            if abs(m) < max(GAP, SURE * 1.25 * noise / size ** 0.5) or (d[-1] - d[0]) / np.timedelta64(1, "D") < 30 * MONTHS or np.mean(np.sign(a) == np.sign(m)) < SIDE:
                continue
            for c in b:  # deux vents écartés, trois dates chacun, même côté
                one, two = np.abs(diff(b, c)) <= 20, np.abs(diff(b, c)) >= APART
                if min(one.sum(), two.sum()) >= 3 and min(np.median(a[one]) * np.sign(m), np.median(a[two]) * np.sign(m)) >= SECTOR:
                    return i, i + size, float(m)
    return None


def find(e):
    out = []
    for (s, n), g in e.sort_values("date").groupby(["serie", "numero"]):
        if len(g) >= DATES:
            f = spell(g.ecart.to_numpy(), g.vent.to_numpy(), g.date.to_numpy())
            if f:
                out.append(dict(serie=s, numero=int(n), debut=str(g.date.iloc[f[0]])[:10], fin=str(g.date.iloc[f[1] - 1])[:10], dates=f[1] - f[0], ecart=round(f[2], 1)))
    return out


def judge():
    r = pd.read_csv(READINGS, parse_dates=["date"])
    e = gaps(r)
    n = e.groupby(["serie", "numero"]).size()
    rng, draws = np.random.default_rng(55), []
    for _ in range(DRAWS):  # hasard : chaque jour, les écarts sont redistribués entre les machines de la rangée
        f = e.copy()
        f["ecart"] = f.groupby(["serie", "date"]).ecart.transform(lambda x: rng.permutation(x.to_numpy()))
        draws.append(len(find(f)))
    b = dict(machines=int((n >= DATES).sum()), dates_par_machine=float(n[n >= DATES].median()) if (n >= DATES).any() else 0, ecart_ordinaire=round(float(e.ecart.abs().median()), 1), designees=find(e), hasard=round(float(np.mean(draws)), 2))
    b["129"], b["130"] = b["machines"] >= 40, bool(b["designees"]) and b["hasard"] <= 0.2
    REPORT.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return b


if __name__ == "__main__":
    print(json.dumps(judge(), ensure_ascii=False, indent=1))
