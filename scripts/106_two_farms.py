"""Deux parcs à capteurs publics, en Grèce et en Irlande du Nord : une machine y est-elle mal alignée ? (docs/protocole_solutions.md, essai 32)

    pip install pandas pyarrow
    python scripts/106_two_farms.py inventer                     # le laser sur un parc inventé -> results/deux_parcs_simulation.json
    python scripts/106_two_farms.py lire --grece DOSSIER         # le classeur, 1 Go une fois ouvert, réduit à six colonnes -> DOSSIER/grece.parquet
    python scripts/106_two_farms.py juger --grece D --irlande D  # -> results/deux_parcs_machines.csv et _bilan.json

Grèce : SCADA__monitoring_dataset_2020.xlsx, Zenodo 14546480, CC BY 4.0. Irlande du Nord : Altahullion, Zenodo 19948235, CC BY 4.0 (RES pour TRIG) ; ouvrir turbine_data.zip et lidar_data.zip dans le même dossier.

La méthode est celle de l'essai 31 (scripts/105_large_farm.py). En Irlande, une seule machine a une girouette publiée : le vent vient d'un laser posé au sol, donc sans girouette.
"""
import argparse
import importlib.util
import json
import re
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "results"
FILE = "SCADA__monitoring_dataset_2020.xlsx"
WANTED = {"Timestamp": "t", "Avg. direction [°]": "nac", "Ambient WindDir Relative Avg. [°]": "vane", "Grid Production Power Avg. [W]": "p", "Blades PitchAngle Avg. [°]": "pas", "Active power limit [W]": "limite"}
HUB, WAKE, WIDE = "Wind Direction (deg) at 48m", 400, 25  # moyeu à 49 m ; le laser est dans le sillage d'une machine à moins de tant de mètres, à tant de degrés près
LIDAR = (54.953964, -7.0326111)
BIG, TWICE = 3.0, 2.0  # défaut d'une machine ; défaut d'un parc entier


def _method():
    spec = importlib.util.spec_from_file_location("s105", Path(__file__).with_name("105_large_farm.py"))
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


G = _method()


def everyone(n):
    return [(i, j, 0) for i in range(n) for j in range(i + 1, n)]


def halves(P, V, wind, late, names, sign=1):
    """Défaut de chaque machine sur toute la période, puis sur chaque moitié."""
    pairs, out = everyone(len(names)), None
    for word, k in (("", np.ones(len(late), bool)), ("_1", ~late), ("_2", late)):
        q, curve = G.defects(P[k], V[k], wind[k], pairs)
        if sign < 0:
            q = q.assign(defaut=-q.defaut, girouette_moyenne=-q.girouette_moyenne, bas_95=-q.haut_95, haut_95=-q.bas_95)
        q = q[["defaut", "bas_95", "haut_95"]].add_suffix(word).assign(**{f"courbure{word}": curve})
        out = q if out is None else out.join(q)
    out.insert(0, "machine", names)
    return out


def alone(P, X, wind, late, names):
    """Chaque machine à son tour : son seul angle au laser, face à la puissance des autres. Une erreur commune du laser grossit alors l'écart mais n'accuse pas une machine droite, au contraire du calcul d'ensemble (vu sur le parc inventé)."""
    rows = []
    for i in range(len(names)):
        x = np.zeros_like(X)
        x[:, i] = X[:, i]
        rows.append(halves(np.where(np.isfinite(X[:, [i]]), P, np.nan), x, wind, late, names).iloc[[i]])
    return pd.concat(rows, ignore_index=True)


def named(t):
    """Machines à 3° ou plus, du même côté dans les deux moitiés, sans zéro dans l'intervalle de chacune."""
    s = np.sign(t.defaut)
    ok = t.defaut.abs() >= BIG
    for w in ("_1", "_2"):
        ok &= (s * t[f"defaut{w}"] > 0) & ((t[f"bas_95{w}"] > 0) | (t[f"haut_95{w}"] < 0))
    return ok


def whole(t):
    """Le parc entier penche-t-il ? Médiane à 2° ou plus et 80 % des machines du même côté, dans chaque moitié."""
    m = [float(t[f"defaut{w}"].median()) for w in ("_1", "_2")]
    return bool(m[0] * m[1] > 0 and all(abs(v) >= TWICE for v in m) and all((np.sign(t[f"defaut{w}"]) == np.sign(m[0])).mean() >= 0.8 for w in ("_1", "_2")))


def report(t):
    gr, ir, one = (t[t.parc == p].reset_index(drop=True) for p in ("Grèce", "Altahullion, laser", "Altahullion, girouette"))
    apart = round(float((gr.defaut_1 - gr.defaut_2).abs().median()), 1)
    a, b = float(one.defaut.iloc[0]), float(ir[ir.machine == "T11"].defaut.iloc[0])
    out = dict(critere_65=dict(ecart_median_entre_moities=apart, tenu=bool(apart <= 1.5)),
               critere_66=dict(machines=gr.machine[named(gr)].tolist(), mediane=round(float(gr.defaut.median()), 1), parc_entier=whole(gr), tenu=bool(named(gr).any() or whole(gr))),
               critere_67=dict(T11_girouette=round(a, 1), T11_laser=round(b, 1), tenu=bool(max(abs(a), abs(b)) < BIG or (a * b > 0 and min(abs(a), abs(b)) >= BIG))),
               critere_68=dict(machines=ir.machine[named(ir)].tolist(), mediane=round(float(ir.defaut.median()), 1), tenu=bool(named(ir).any())))
    return out


def behind(places):
    """Directions où le laser est dans le sillage d'une machine proche."""
    east = (places.Longitude - LIDAR[1]) * 111320 * np.cos(np.radians(LIDAR[0]))
    north = (places.Latitude - LIDAR[0]) * 111320
    return np.degrees(np.arctan2(east, north))[np.hypot(east, north) < WAKE] % 360


def against(laser, Y):
    """Angle du vent vu par le laser, face à chaque nacelle, centré. Le laser confond parfois l'avant et l'arrière : on suit la majorité des nacelles."""
    for _ in range(3):
        X = G.cd(laser[:, None], Y)
        mid = G.around(X, 0)
        back = np.abs(np.nanmedian(G.cd(X, mid), 1)) > 90
        laser = np.where(back, (laser + 180) % 360, laser)
    X = G.cd(laser[:, None], Y)
    return laser, G.cd(X, G.around(X, 0))


def ireland(folder):
    places = pd.read_csv(folder / "Altahullion_turbine_metadata.csv", encoding="utf-8-sig")
    ids = places.dropna(subset=["Station ID"]).assign(s=lambda q: q["Station ID"].astype(int).astype(str)).set_index("s")["Turbine Name"]
    d = pd.read_parquet(next(folder.rglob("scada_df_ALTA2_*.parquet")))
    d = d.set_index("TimeStamp") if "TimeStamp" in d.columns else d
    d.columns = [tuple(re.findall(r"'([^']+)'", c)) if isinstance(c, str) else c for c in d.columns]
    stations = [s for s in ids.index if (s, "YawPos_Value_mean") in d.columns]
    lid = pd.concat([pd.read_parquet(f, columns=["Time and Date", HUB]) for f in sorted(folder.rglob("Wind10_*.parquet"))])
    lid = lid.assign(t=pd.to_datetime(lid["Time and Date"])).drop_duplicates("t").set_index("t")[HUB]
    d.index = pd.to_datetime(d.index).tz_localize(None) if pd.to_datetime(d.index).tz is None else pd.to_datetime(d.index).tz_convert(None)
    d = d[~d.index.duplicated()].join(lid.where(lid.between(0, 360)), how="inner").sort_index()
    P, Y = (d[[(s, c) for s in stations]].to_numpy(float) for c in ("ActPower_Value_mean", "YawPos_Value_mean"))
    laser, X = against(d[HUB].to_numpy(float), Y % 360)
    for b in behind(places):
        laser[np.abs(G.cd(laser, b)) <= WIDE] = np.nan
    X[~np.isfinite(laser)] = np.nan
    late, names = (d.index >= "2025-12-01"), [ids[s] for s in stations]
    p, x = G.keep(P * 1500 / 1330, X, Y % 360)
    t = alone(p, x, laser, late, names)
    own = np.zeros_like(X)
    k = names.index("T11")
    vane = d[(stations[k], "FTAnem1_WndDirec_mean")].to_numpy(float)
    own[:, k] = G.cd(vane, 0)
    p, v = G.keep(P * 1500 / 1330, own, Y % 360)
    slope = G.follow((Y % 360)[:, [k]], own[:, [k]])
    one = halves(p, v, laser, late, names, 1 if slope > 0 else -1).iloc[[k]]
    return t, one, dict(releves=len(d), jours_communs=int(d.index.normalize().nunique()), girouette_pente=slope, laser_sur_girouette=dilution(own[:, k], x[:, k]))


def dilution(vane, x):
    """Pente de l'angle du laser selon la girouette de T11 : contrôle de signe et de cohérence."""
    k = np.isfinite(vane + x) & (np.abs(vane) < 20)
    return round(float(np.polyfit(vane[k], x[k], 1)[0]), 2) if k.sum() > 100 else None


def _sheet(a):
    path, name, part, words = a
    head: list = []
    rows = []
    with zipfile.ZipFile(path).open(part) as h:
        for _, e in ElementTree.iterparse(h):  # noqa: S314 (classeur public, lu sans entité externe)
            if not e.tag.endswith("}row"):
                continue
            cells = {re.sub(r"\d", "", c.get("r", "")): (words[int(v)] if c.get("t") == "s" else v) for c in e for v in [next((x.text for x in c if x.tag.endswith("}v")), None)] if v is not None}
            if not head:
                head = [(k, WANTED[v]) for k, v in cells.items() if v in WANTED]
            else:
                rows.append({v: cells.get(k) for k, v in head})
            e.clear()
    d = pd.DataFrame(rows)
    d["t"] = pd.to_datetime(d.t, errors="coerce")
    for c in d.columns.drop("t"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d.assign(machine=name[:4])


def lire(folder):
    z = zipfile.ZipFile(folder / FILE)
    rel = {re.search(r'Id="([^"]+)"', m)[1]: re.search(r'Target="([^"]+)"', m)[1] for m in re.findall(r"<Relationship [^>]+>", z.read("xl/_rels/workbook.xml.rels").decode())}  # type: ignore[index]
    words: list = []
    with z.open("xl/sharedStrings.xml") as h:
        for _, e in ElementTree.iterparse(h):  # noqa: S314
            if e.tag.endswith("}si"):
                words.append("".join(x.text or "" for x in e.iter() if x.tag.endswith("}t")))
                e.clear()
    todo = [(folder / FILE, n, "xl/" + rel[r], words) for n, r in re.findall(r'<sheet [^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', z.read("xl/workbook.xml").decode()) if n.endswith("_data.csv")]
    with ProcessPoolExecutor(3) as ex:
        pd.concat(ex.map(_sheet, todo)).to_parquet(folder / "grece.parquet", index=False)


def greece(folder):
    d = pd.read_parquet(folder / "grece.parquet").dropna(subset=["t"]).drop_duplicates(["machine", "t"])
    rated, names = float(d.p.quantile(0.999)), sorted(d.machine.unique())
    free = d.limite.isna() | (d.limite >= 0.98 * d.limite.max())  # production non bridée par le réseau
    d = d[(d.pas <= G.PITCH) & free]
    when = pd.DatetimeIndex(np.sort(d.t.unique()))
    P, V, Y = (d.pivot(index="t", columns="machine", values=c).reindex(index=when, columns=names).to_numpy() for c in ("p", "vane", "nac"))
    Y, V = Y % 360, G.cd(V, 0)
    wind, slope = G.farm_wind(Y), G.follow(Y, V)
    P, V = G.keep(P * 1500 / rated, V, Y)
    return halves(P, V, wind, when >= "2020-04-01", names, 1 if slope > 0 else -1), dict(puissance_maximale_kw=round(rated / 1000), releves=len(when), girouette_pente=slope)


def juger(greek, irish):
    a, info = greece(greek)
    b, one, more = ireland(irish)
    t = pd.concat([a.assign(parc="Grèce"), b.assign(parc="Altahullion, laser"), one.assign(parc="Altahullion, girouette")])
    t = t[["parc", *t.columns.drop("parc")]].round(2)
    t.to_csv(RESULTS / "deux_parcs_machines.csv", index=False)
    r = report(t) | dict(grece=info, irlande=more)
    (RESULTS / "deux_parcs_bilan.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(t.to_string(), json.dumps(r, ensure_ascii=False), sep="\n")


def inventer():
    """Sept machines et un laser au sol : le vent du laser n'est pas tout à fait celui de chaque machine."""
    rng, n, T, out = np.random.default_rng(6), 7, 25000, {}
    true = np.array([8, -6, 4, 0, 0, 0, 0.0])
    for noise in (0, 3, 6):
        wind = np.cumsum(rng.normal(0, 3, T)) % 360
        speed, turn = 7 + 2.5 * np.sin(np.cumsum(rng.normal(0, 0.03, T))), rng.normal(0, 4, (T, n)) + rng.normal(0, 3, (T, 1))  # à chacune, et rafales communes
        P = 1.6 * speed[:, None] ** 3 * np.exp(rng.normal(0, 0.12, (T, n))) * np.cos(np.radians(turn + true)) ** 2
        Y = (wind[:, None] + turn + true + rng.uniform(0, 360, n)) % 360
        laser = (wind + rng.normal(0, noise, T) + 180 * (rng.random(T) < 0.03)) % 360
        good, X = against(laser, Y)
        p, x = np.where((P >= 150) & (P <= 1200), P, np.nan), np.where(np.abs(X) <= 20, X, np.nan)
        late, names = np.arange(T) > T // 2, [f"M{i}" for i in range(n)]
        both = {"ensemble": halves(np.where(np.isfinite(x), p, np.nan), x, good, late, names), "seule": alone(p, x, good, late, names)}
        out[f"bruit_{noise}"] = {k: dict(trouves=t.defaut.round(1).tolist(), nommees=t.machine[named(t)].tolist()) for k, t in both.items()}
    r = dict(vrais_defauts=true.tolist(), **out)
    (RESULTS / "deux_parcs_simulation.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["inventer", "lire", "juger"])
    ap.add_argument("--grece", type=Path)
    ap.add_argument("--irlande", type=Path)
    a = ap.parse_args()
    if a.etape == "juger":
        juger(a.grece, a.irlande)
    elif a.etape == "lire":
        lire(a.grece)
    else:
        inventer()
