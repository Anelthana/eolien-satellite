"""Marge d'erreur de la 1.5.0 (docs/protocole_marges.md) : part de l'œil, réglage, jugement. Depuis les lectures et annotations publiées, sans image.

  regler  moitié « réglage » des lieux : ce que l'œil et l'outil apportent chacun à l'écart, puis les marges qui en découlent
          (--ecrire les met dans le calibration.json de --models)
  juger   marges d'avant et d'après, sur la moitié « contrôle » et contre le laser estonien, avec les critères du protocole
  verifier  mêmes scènes simulées avec les deux jeux de marges : rien d'autre ne doit changer

Écart entre l'outil et un regard = erreur de l'outil - erreur de ce regard. Plusieurs regards sur une même photo donnent le bruit de l'œil ; ce qui
reste, même d'un regard à l'autre, est compté à l'outil. Une erreur que l'œil refait à chaque regard lui est donc comptée aussi : c'est une borne prudente.
"""
import argparse
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.engine import MODELS
from eolien.fusion import Interval, diff

ROOT = Path(__file__).resolve().parents[1]
OLD = dict(seule=([0.9558, 0.9704], [11.4, 7.1, 5.4]), double=([0.9925, 0.9958, 0.9969, 0.9979], [12.9, 7.6, 7.2, 6.6, 5.7]))  # 1.4.0 et 1.5.0
SHARP = 10.0  # marge d'avant sous 10° : lecture « nette »
U = np.arange(-90, 90, 0.5)
TOOL, EYE = np.geomspace(1, 14, 80), np.geomspace(1, 9, 50)  # échelles essayées, en degrés
LAWS = dict(queues_longues=3.0, normale=np.inf)
STEPS = np.arange(4, 25, 0.5)
LEVEL, DRAWS = 0.9, 1000


def axis(a, b):
    """Écart d'axe, de -90 à 90°."""
    return (diff(a, b) + 90) % 180 - 90


def half(place):
    """Moitié d'un lieu, fixée par l'empreinte de son nom."""
    return "controle" if hashlib.sha256(place.encode()).digest()[0] % 2 else "reglage"


def angles(looks):
    """Regards chiffrés ; « illisible » et les cases vides sont laissés de côté."""
    return [float(x) for x in looks if str(x).replace(".", "", 1).isdigit()]


def cases():
    """Lectures acceptées par la 1.5.0 et annotées : azimut retenu, tous les regards, tirage au sort, moitié."""
    D = pd.read_csv(ROOT / "results/libre_lectures.csv").rename(columns=dict(apres_lu="lu", apres_marge="avant"))
    D = D[D.apres_ok].reset_index(drop=True)
    at, share = {k: i for i, k in enumerate(zip(D.file, D.id))}, float(D.suspect.mean())
    drawn, kept, looks = np.zeros(len(D), bool), np.full(len(D), np.nan), [[] for _ in range(len(D))]
    for name in ("libre", "dinov3", "gros_plan"):  # trois séances d'annotation à l'aveugle sur ces photos
        for r in pd.read_csv(ROOT / f"data/{name}_jugements.csv").to_dict("records"):
            i = at.get((r["file"], r["id"]))
            if i is None:
                continue
            drawn[i] |= not r["repechee"] if name == "gros_plan" else r["tire"]
            if r["etat"] == "ok":
                kept[i] = r["azimut"] if np.isnan(kept[i]) else kept[i]
                looks[i] += angles(str(r["regards"]).split() if name == "gros_plan" else [r[f"regard_{k}"] for k in (1, 2, 3)])
    D = D.assign(tire=drawn, annote=kept, regards=looks, part=D.lieu_id.map(half), nette=D.avant < SHARP)
    D = D[(D.tire | D.suspect) & D.annote.notna() & (D.regards.map(len) > 0)]
    return D.reset_index(drop=True), share


def sessions(D):
    """Mêmes réseaux (1.4.0) et mêmes marges (1.3.1), deux séances d'annotation : le premier examen mondial et la moitié réglage du second."""
    k = ["file", "id"]
    first = pd.read_csv(ROOT / "results/monde_lectures.csv").merge(pd.read_csv(ROOT / "data/monde_jugements.csv")[[*k, "etat", "azimut", "tirage", "regards"]], on=k)
    first = first[first.rc3_ok & (first.etat == "ok") & first.tirage].rename(columns=dict(rc3_lu="lu", rc3_marge="avant", azimut="annote"))
    first["regards"] = first.regards.map(lambda r: angles(str(r).split(";")))
    second = D[D.tire & D.avant_ok].drop(columns=["lu", "avant"]).rename(columns=dict(avant_lu="lu", avant_marge="avant"))
    out = {}
    for name, q in (("premier_examen", first), ("second_examen_reglage", second)):
        q = q.assign(suspect=False, tire=True, nette=q.avant < SHARP).reset_index(drop=True)
        m = dict(avant=q.avant)
        h = held(q, 0.0, m, LAWS["queues_longues"])
        out[name] = dict(annotation_dans_la_marge=raw(q, m), axe_vrai_dans_la_marge=h["axe_vrai_dans_la_marge"]["avant"]["ensemble"], erreur_90_sous=h["erreur_90_sous"])
    return out


def weights(D, share):
    """Les lectures suspectes sont toutes annotées, les autres tirées au sort : chacune compte pour sa vraie part."""
    s = D.suspect.to_numpy()
    return np.where(s, share / (1 - share) * (~s).sum() / max(s.sum(), 1), 1.0)


def law(x, scale, nu):
    """Log-densité d'une erreur de cette échelle (colonnes), de somme 1 sur la grille des axes."""
    def f(x):
        z = (np.asarray(x)[..., None] / scale) ** 2
        return -z / 2 if np.isinf(nu) else -(nu + 1) / 2 * np.log1p(z / nu)
    return f(x) - np.log(np.exp(f(U)).sum(0))


def likelihood(D, nu):
    """Log-vraisemblance de chaque photo (n, échelles de l'outil, échelles de l'œil)."""
    tool, out = law(U, TOOL, nu), np.empty((len(D), len(TOOL), len(EYE)))
    for i, (lu, looks) in enumerate(zip(D.lu, D.regards)):
        q = sum(law((axis(lu, r) - U + 90) % 180 - 90, EYE, nu) for r in looks)
        with np.errstate(divide="ignore"):
            out[i] = np.log(np.exp(tool).T @ np.exp(q - q.max(0))) + q.max(0)
        for k in np.flatnonzero((out[i] < q.max(0) - 600).any(1)):  # loi normale : un très grand écart a une densité trop petite pour la machine
            both = q + tool[:, [k]]
            out[i, k] = np.log(np.exp(both - both.max(0)).sum(0)) + both.max(0)
    return out


def fit(L, sharp, w):
    """Échelles les plus vraisemblables : outil sur les lectures nettes, outil sur les autres, œil (commun)."""
    S = np.stack([np.tensordot(w * k, L, 1) for k in (sharp, ~sharp)])
    b = int(S.max(1).sum(0).argmax())
    return int(S[0, :, b].argmax()), int(S[1, :, b].argmax()), b


def within(nu, scales, widths):
    """Part des erreurs sous chaque demi-largeur (échelles, largeurs), par interpolation de la répartition."""
    x = np.arange(0, 90.01, 0.1)
    c = np.cumsum(np.exp(law(x, scales, nu)), 0)
    c = (c - c[0] / 2) / (c[-1] - c[0] / 2)
    return np.stack([np.interp(widths, x, c[:, k]) for k in range(len(scales))])


def resample(D, rng):
    """Poids d'un rééchantillonnage des lieux, avec remise."""
    k = D.groupby("lieu_id", sort=True).ngroup().to_numpy()
    return np.bincount(rng.integers(0, k.max() + 1, k.max() + 1), minlength=k.max() + 1)[k]


def held(D, share, margins, nu):
    """Part des vrais axes contenus par chaque jeu de marges, bruit de l'œil retiré : ensemble, lectures nettes, autres, et intervalle à 95 %."""
    L, w, sharp, rng = likelihood(D, nu), weights(D, share), D.nette.to_numpy(), np.random.default_rng(0)
    inside = {k: within(nu, TOOL, m) for k, m in margins.items()}
    groups = dict(ensemble=np.ones(len(D), bool), nettes=sharp, moins_nettes=~sharp)

    def shares(w):
        a, b, eye = fit(L, sharp, w)
        got = {k: np.where(sharp, t[a], t[b]) for k, t in inside.items()}
        return {k: {g: np.average(v[s], weights=w[s]) for g, s in groups.items()} for k, v in got.items()}, (a, b, eye)

    best, (a, b, eye) = shares(w)
    fitted = float((w * np.where(sharp, L[:, a, eye], L[:, b, eye])).sum())
    boot = [shares(w * resample(D, rng))[0] for _ in range(DRAWS)]
    out = {k: {g: [round(float(v), 3) for v in (best[k][g], *np.quantile([q[k][g] for q in boot], [0.025, 0.975]))] for g in groups} for k in margins}
    reach = np.arange(0.1, 60, 0.1)
    under = {k: round(float(reach[(within(nu, s, reach)[0] >= LEVEL).argmax()]), 1) for k, s in
             (("outil_nettes", TOOL[[a]]), ("outil_moins_nettes", TOOL[[b]]), ("oeil", EYE[[eye]]))}
    return dict(log_vraisemblance=round(fitted, 1), axe_vrai_dans_la_marge=out, erreur_90_sous=under, outil_parfait=round(float(np.average(within(nu, EYE[[eye]], margins["avant"])[0], weights=w)), 3))


def raw(D, margins):
    """Part des annotations retenues que contient la marge, cas tirés au sort seulement : la mesure publiée jusqu'ici."""
    t, off = D.tire.to_numpy(), np.abs(axis(D.lu, D.annote))
    return dict(n=int(t.sum()), **{k: round(float((off <= m)[t].mean()), 3) for k, m in margins.items()},
                **{f"{k}_{g}": round(float((off <= m)[t & s].mean()), 3) for k, m in margins.items() for g, s in (("nettes", D.nette), ("moins_nettes", ~D.nette))})


def tune(D, share):
    """Pour chaque classe, la plus petite marge, par demi-degré, qui contient l'axe dans 90 % des cas en moyenne sur les rééchantillonnages."""
    w, sharp, need = weights(D, share), D.nette.to_numpy(), {}
    for name, nu in LAWS.items():
        L, inside, rng = likelihood(D, nu), within(nu, TOOL, STEPS), np.random.default_rng(0)
        S = np.array([fit(L, sharp, w * resample(D, rng))[:2] for _ in range(DRAWS)])
        need[name] = [float(STEPS[(inside[S[:, k]].mean(0) >= LEVEL).argmax()]) for k in (0, 1)]
    fine, wide = (max(v[k] for v in need.values()) for k in (0, 1))
    return fine, max(fine, wide), need


def renewed(old, meta):
    """Marge d'après pour chaque marge d'avant : même classe de netteté, table de ``meta``."""
    new = {}
    for kind, m in (("seule", meta), ("double", meta["with_shadow"])):
        edges, width = OLD[kind]
        new |= dict(zip(width, Interval(m["conf_edges"], m["half_width_90"])(np.r_[0, edges]).tolist()))
    return np.array([new[x] for x in old])


def regler(a):
    D, share = cases()
    D = D[D.part == "reglage"].reset_index(drop=True)
    fine, wide, need = tune(D, share)
    two = np.array([r[:2] for r, t in zip(D.regards, D.tire) if t and len(r) > 1])
    gap = np.abs(axis(two[:, 0], two[:, 1]))
    res = dict(cas=len(D), lieux=int(D.lieu_id.nunique()), tires=int(D.tire.sum()), suspects=int(D.suspect.sum()),
               deux_regards=dict(n=len(gap), ecart_median=float(np.median(gap)), sous_80=round(float(np.quantile(gap, 0.8)), 1), sous_90=round(float(np.quantile(gap, 0.9)), 1)),
               annotation_dans_la_marge=raw(D, dict(avant=D.avant)), sans_le_bruit_de_l_oeil={k: held(D, share, dict(avant=D.avant), nu) for k, nu in LAWS.items()},
               memes_reseaux_deux_seances=sessions(D), marges_necessaires=need, nettes=fine, moins_nettes=wide)
    a.out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(res, indent=1, ensure_ascii=False))
    if a.ecrire:
        f = a.models / "calibration.json"
        c, (edges, width) = json.loads(f.read_text()), OLD["seule"]
        why = f"{len(D)} photos du monde annotées ({res['lieux']} lieux), bruit de l'œil retiré : docs/protocole_marges.md"
        more = " ; jamais plus fine que deux lectures concordantes"
        c |= dict(conf_edges=edges, half_width_90=[max(width[0], wide), fine, fine], with_shadow=dict(conf_edges=OLD["double"][0][:1], half_width_90=[wide, fine], n=len(D), source=why))
        c["source"] = c["source"].removesuffix(more) + more
        c.pop("coverage_leave_one_acquisition_out", None)  # mesurée avec l'ancienne table
        f.write_text(json.dumps(c, indent=1, ensure_ascii=False) + "\n")


def laser(meta, reading):
    """Estonie, ensemble principal de docs/protocole_laser.md : part des écarts au laser sous la marge. Un demi-tour compte comme un raté."""
    d = pd.read_csv(ROOT / "results/libre_laser_estonie.csv")
    d = d[(d.etalement <= 10) & d.jour_unique & (d.minutes <= 10) & (d[f"statut_v150_{reading}"] == "ok")].reset_index(drop=True)
    off, rng = d[f"ecart_v150_{reading}"].abs(), np.random.default_rng(0)
    d["lieu_id"] = (d.lat // 0.018).astype(int).astype(str) + "_" + (d.lon // 0.035).astype(int).astype(str)  # carrés de 2 km environ
    boot, out = [resample(d, rng) for _ in range(DRAWS)], dict(n=len(d), carres=int(d.lieu_id.nunique()), ecart_median=round(float(off.median()), 2))
    for k, m in (("avant", d[f"marge90_v150_{reading}"].to_numpy()), ("apres", renewed(d[f"marge90_v150_{reading}"], meta))):
        ok = (off <= m).to_numpy()
        out[k] = dict(sous_la_marge=round(float(ok.mean()), 3), intervalle_95=[round(float(v), 3) for v in np.quantile([np.average(ok, weights=w) for w in boot], [0.025, 0.975])],
                      marge_moyenne=round(float(m.mean()), 1), score=round(float((2 * m + 20 * np.maximum(off - m, 0)).mean()), 1))
    return out


def juger(a, part="controle"):
    meta, (D, share) = json.loads((a.models / "calibration.json").read_text()), cases()
    D = D[D.part == part].reset_index(drop=True)
    m = dict(avant=D.avant.to_numpy(), apres=renewed(D.avant, meta))
    world = {k: held(D, share, m, nu) for k, nu in LAWS.items()}
    res = dict(monde=dict(cas=len(D), lieux=int(D.lieu_id.nunique()), annotation_dans_la_marge=raw(D, m), sans_le_bruit_de_l_oeil=world),
               estonie=dict(avec_l_heure=laser(meta, "complet"), sans_l_heure=laser(meta, "seule")))
    got = {k: v[0] for k, v in world["queues_longues"]["axe_vrai_dans_la_marge"]["apres"].items()}
    res["criteres"] = dict(monde_ensemble=got["ensemble"] >= 0.87, monde_chaque_classe=min(got["nettes"], got["moins_nettes"]) >= 0.83,
                           **{f"estonie_{k}": v["apres"]["sous_la_marge"] >= LEVEL for k, v in res["estonie"].items()})
    a.out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return res


def verifier(a, scenes=50):
    """Directions, statuts, motifs... : tout doit être identique d'un jeu de marges à l'autre, sauf la marge."""
    from eolien.engine import Engine
    from eolien.pipeline import Settings, process_scene
    from eolien.selftest import make_scene

    engine, sun, view = Engine(a.models), dict(sun_azimuth=150, sun_elevation=45), dict(off_nadir=18, view_azimuth=202)
    tables = [engine.meta | dict(conf_edges=OLD["seule"][0], half_width_90=OLD["seule"][1], with_shadow=dict(zip(("conf_edges", "half_width_90"), OLD["double"]))), engine.meta]
    uses = [sun | view, view, sun, sun | view | dict(close_up=1.7), sun | view | dict(wind_from=100, wind_speed=8)]
    looks, seen, other = [(0.5, 1), (1, 1), (1.5, 1), (0.5, 0.4), (0.8, 0.4)], [], []  # pixel en mètres, taille des machines
    with tempfile.TemporaryDirectory() as d:
        for k in range(scenes):
            (res, size), use, got = looks[k // 5 % 5], uses[k % 5], []
            truth = make_scene(Path(d) / "s.tif", seed=k, res=res, size=size, odd=(2, 6) if k % 2 else ())
            for engine.meta in tables:
                got.append(process_scene(Path(d) / "s.tif", [dict(id=i, lon=x, lat=y) for i, x, y, _ in truth], engine, Settings(hub_height=80, **use))[0])
            for old, new in zip(*got):
                seen.append((old.pop("half_width_90_deg"), new.pop("half_width_90_deg")))
                other += [(k, f, old[f], new[f]) for f in old if old[f] != new[f]]
    print(dict(scenes=scenes, machines=len(seen), autres_differences=len(other), marges=Counter(seen).most_common()), *other[:5])
    return seen, other


if __name__ == "__main__":
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("etape", choices=["regler", "juger", "verifier"])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--models", type=Path, default=MODELS)
    ap.add_argument("--ecrire", action="store_true")
    a = ap.parse_args()
    if a.etape != "verifier" and a.out is None:
        ap.error("--out est obligatoire pour cette étape")
    globals()[a.etape](a)
