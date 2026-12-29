"""Deux parcs à capteurs publics, en Grèce et en Irlande du Nord : une machine y est-elle mal alignée ? (docs/protocole_solutions.md, essai 32)

    pip install pandas pyarrow
    python scripts/106_two_farms.py inventer                     # le laser sur un parc inventé -> results/deux_parcs_simulation.json
    python scripts/106_two_farms.py lire --grece DOSSIER         # le classeur, 1 Go une fois ouvert, réduit à six colonnes -> DOSSIER/grece.parquet
    python scripts/106_two_farms.py juger --grece D --irlande D  # -> results/deux_parcs_machines.csv et _bilan.json

Grèce : SCADA__monitoring_dataset_2020.xlsx, Zenodo 14546480, CC BY 4.0. Irlande du Nord : Altahullion, Zenodo 19948235, CC BY 4.0 (RES pour TRIG) ; ouvrir turbine_data.zip et lidar_data.zip dans le même dossier.

La méthode est celle de l'essai 31 (scripts/105_large_farm.py). En Irlande, la seule girouette publiée est vide : le vent vient d'un laser posé au sol, donc sans girouette.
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
HUB, SPEED, WAKE, WIDE = "Wind Direction (deg) at 48m", "Horizontal Wind Speed (m/s) at 48m", 400, 25  # moyeu à 49 m ; le laser est dans le sillage d'une machine à moins de tant de mètres, à tant de degrés près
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


def halves(P, V, wind, late, names, sign=1, pairs=None):
    """Défaut de chaque machine sur toute la période, puis sur chaque moitié."""
    pairs, out = pairs or everyone(len(names)), None
    for word, k in (("", np.ones(len(late), bool)), ("_1", ~late), ("_2", late)):
        q, curve = G.defects(P[k], V[k], wind[k], pairs)
        if sign < 0:
            q = q.assign(defaut=-q.defaut, girouette_moyenne=-q.girouette_moyenne, bas_95=-q.haut_95, haut_95=-q.bas_95)
        q = q[["defaut", "bas_95", "haut_95"]].add_suffix(word).assign(**{f"courbure{word}": curve})
        out = q if out is None else out.join(q)
    out.insert(0, "machine", names)
    return out


def alike(P):
    """Après coup : chaque machine avec les quatre dont la puissance lui ressemble le plus. Le plan du parc grec n'est pas donné."""
    c = pd.DataFrame(P).corr().to_numpy()
    return [(i, j, 0) for i, j in sorted({(min(i, j), max(i, j)) for i in range(len(c)) for j in np.argsort(-c[i])[1:5]})]


def middle(Y):
    """Après coup : vent du parc, médiane des nacelles. Une nacelle dont le nord a sauté de 100° ne le déplace plus."""
    first = Y[:, [int(np.isfinite(Y).sum(0).argmax())]]
    X = G.cd(Y, first)
    return (first[:, 0] + np.nanmedian(X - np.nanmedian(X, 0), 1)) % 360


def clocks(d, lid, speed, stations):
    """Après coup : remet chaque machine à l'heure du laser. Le décalage se lit sur la vitesse du vent, avant et après le passage à l'heure d'hiver."""
    out, moved = {}, {}
    summer = d.index < pd.Timestamp("2025-10-26")
    for s in stations:
        wind = d[(s, "AcWindSp_AcWindSp_mean")]
        shift = np.zeros(len(d), int)
        for word, k in (("été", summer), ("hiver", ~summer)):
            fit = {n: wind[k].corr(speed.shift(n, freq="10min").reindex(d.index[k])) for n in range(-12, 13)}
            shift[k] = max(fit, key=lambda q: fit[q])
            moved.setdefault(s, {})[word] = int(10 * shift[k][0])
        for c in ("ActPower_Value_mean", "YawPos_Value_mean", "FTAnem1_WndDirec_mean"):
            if (s, c) in d.columns:
                out[(s, c)] = d[(s, c)].reindex(d.index + pd.to_timedelta(10 * shift, unit="min")).to_numpy()
    q = pd.DataFrame(list(out.values()), columns=d.index).T
    q.columns = pd.Index(list(out), tupleize_cols=False)
    return q, moved


def alone(P, X, wind, late, names):
    """Chaque machine à son tour : son seul angle au laser, face à la puissance des autres. Une erreur commune du laser grossit alors l'écart mais n'accuse pas une machine droite, au contraire du calcul d'ensemble (vu sur le parc inventé)."""
    rows = []
    for i in range(len(names)):
        x = np.zeros_like(X)
        x[:, i] = X[:, i]
        rows.append(halves(np.where(np.isfinite(X[:, [i]]), P, np.nan), x, wind, late, names).iloc[[i]])
    return pd.concat(rows, ignore_index=True)


def strength(P, X, wind, pairs):
    """Ce qu'un défaut de 5° change à la puissance d'un relevé à l'autre, face à l'écart ordinaire entre deux machines, dans un même secteur de vent."""
    L, noise = np.log(P), []
    for i, j, _ in pairs:
        d = pd.Series(L[:, i] - L[:, j])
        noise.append(float((d - d.groupby(np.nan_to_num(wind) // G.SECTOR).transform("mean")).std()))
    spread = float(np.nanmedian(np.nanstd(np.where(np.isfinite(P), X, np.nan), 0)))
    return dict(angle_ecart_type=round(spread, 1), effet_5_degres_pct=round(100 * 2 * 1.4 * np.radians(5) * np.radians(spread), 1), ecart_ordinaire_pct=round(100 * float(np.median(noise))))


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
    gr, ir = (t[t.parc == p].reset_index(drop=True) for p in ("Grèce", "Altahullion"))
    apart = round(float((gr.defaut_1 - gr.defaut_2).abs().median()), 1)
    out = dict(critere_65=dict(ecart_median_entre_moities=apart, tenu=bool(apart <= 1.5)),
               critere_66=dict(machines=gr.machine[named(gr)].tolist(), mediane=round(float(gr.defaut.median()), 1), parc_entier=whole(gr), tenu=bool(named(gr).any() or whole(gr))),
               critere_67=dict(tenu=None, pourquoi="la girouette de T11 est vide : sept relevés, tous à zéro"),
               critere_68=dict(machines=ir.machine[named(ir)].tolist(), mediane=round(float(ir.defaut.median()), 1), tenu=bool(named(ir).any())))
    return out


def behind(places):
    """Directions où le laser est dans le sillage d'une machine proche."""
    east = (places.Longitude - LIDAR[1]) * 111320 * np.cos(np.radians(LIDAR[0]))
    north = (places.Latitude - LIDAR[0]) * 111320
    return np.degrees(np.arctan2(east, north))[np.hypot(east, north) < WAKE] % 360


def against(laser, Y, block=0):
    """Angle du vent vu par le laser, face à chaque nacelle, centré. Le laser confond parfois l'avant et l'arrière : on suit la majorité des nacelles. ``block`` : recentre tous les tant de relevés, si le nord des nacelles bouge."""
    for _ in range(3):
        X = G.cd(laser[:, None], Y)
        mid = G.around(X, 0)
        back = np.abs(np.nanmedian(G.cd(X, mid), 1)) > 90
        laser = np.where(back, (laser + 180) % 360, laser)
    X = G.cd(laser[:, None], Y)
    part = np.arange(len(X)) // block if block else np.zeros(len(X), int)
    for b in np.unique(part):
        X[part == b] = G.cd(X[part == b], G.around(X[part == b], 0))
    return laser, X


def ireland(folder, fixed=False):
    places = pd.read_csv(folder / "Altahullion_turbine_metadata.csv", encoding="utf-8-sig")
    ids = places.dropna(subset=["Station ID"]).assign(s=lambda q: q["Station ID"].astype(int).astype(str)).set_index("s")["Turbine Name"]
    d = pd.read_parquet(next(folder.rglob("scada_df_ALTA2_*.parquet")))
    d = d.set_index("TimeStamp") if "TimeStamp" in d.columns else d
    d.columns = [tuple(re.findall(r"'([^']+)'", c)) if isinstance(c, str) else c for c in d.columns]
    stations = [s for s in ids.index if (s, "YawPos_Value_mean") in d.columns]
    lid = pd.concat([pd.read_parquet(f, columns=["Time and Date", HUB, SPEED]) for f in sorted(folder.rglob("Wind10_*.parquet"))])
    lid = lid.assign(t=pd.to_datetime(lid["Time and Date"])).drop_duplicates("t").set_index("t").sort_index()
    speed, lid = lid[SPEED].where(lid[SPEED].between(0, 60)), lid[HUB]
    d.index = pd.to_datetime(d.index).tz_localize(None) if pd.to_datetime(d.index).tz is None else pd.to_datetime(d.index).tz_convert(None)
    d, moved = d[~d.index.duplicated()].sort_index(), None
    if fixed:
        d, moved = clocks(d, lid, speed, stations)
    d = d.join(lid.where(lid.between(0, 360)), how="inner").sort_index()
    P, Y = (d[[(s, c) for s in stations]].to_numpy(float) for c in ("ActPower_Value_mean", "YawPos_Value_mean"))
    laser, X = against(d[HUB].to_numpy(float), Y % 360, 2016 if fixed else 0)
    for b in behind(places):
        laser[np.abs(G.cd(laser, b)) <= WIDE] = np.nan
    X[~np.isfinite(laser)] = np.nan
    late, names = (d.index >= "2025-12-01"), [ids[s] for s in stations]
    p, x = G.keep(P * 1500 / 1330, X, Y % 360)
    t = alone(p, x, laser, late, names)
    vane = d[(stations[names.index("T11")], "FTAnem1_WndDirec_mean")]
    kept = np.isfinite(p).sum(0)
    return t, dict(releves=len(d), jours_communs=int(d.index.normalize().nunique()), releves_utiles=int(np.median(kept)), force=strength(p, x, laser, everyone(len(names))), girouette_T11=dict(releves=int(vane.notna().sum()), differents_de_zero=int((vane.fillna(0) != 0).sum())), decalages_minutes=moved and {ids[k]: v for k, v in moved.items()})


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


def greece(folder, fixed=False):
    d = pd.read_parquet(folder / "grece.parquet").dropna(subset=["t"]).drop_duplicates(["machine", "t"])
    rated, names = float(d.p.quantile(0.999)), sorted(d.machine.unique())
    free = d.limite.isna() | (d.limite >= 0.98 * d.limite.max())  # production non bridée par le réseau
    d = d[(d.pas <= G.PITCH) & free]
    when = pd.DatetimeIndex(np.sort(d.t.unique()))
    P, V, Y = (d.pivot(index="t", columns="machine", values=c).reindex(index=when, columns=names).to_numpy() for c in ("p", "vane", "nac"))
    Y, V = Y % 360, G.cd(V, 0)
    wind, slope, pairs = middle(Y) if fixed else G.farm_wind(Y), G.follow(Y, V), alike(P) if fixed else None
    P, V = G.keep(P * 1500 / rated, V, Y)
    return halves(P, V, wind, when >= "2020-04-01", names, 1 if slope > 0 else -1, pairs), dict(puissance_maximale_kw=round(rated), releves=len(when), releves_utiles=int(np.median(np.isfinite(P).sum(0))), girouette_pente=slope, force=strength(P, V, wind, pairs or everyone(len(names))))


def juger(greek, irish):
    out = {}
    for name, fixed in (("regle", False), ("apres_coup", True)):
        (a, info), (b, more) = greece(greek, fixed), ireland(irish, fixed)
        t = pd.concat([a.assign(parc="Grèce"), b.assign(parc="Altahullion")])
        t = t[["parc", *t.columns.drop("parc")]].round(2)
        t.to_csv(RESULTS / ("deux_parcs_machines.csv" if name == "regle" else "deux_parcs_apres_coup.csv"), index=False)
        out[name] = report(t) | dict(grece=info, irlande=more)
        print(t.to_string(), json.dumps(out[name], ensure_ascii=False), sep="\n")
    (RESULTS / "deux_parcs_bilan.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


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
