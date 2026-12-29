"""Ce qui est annoncé tient : les réseaux du dépôt sont ceux qui ont été examinés, et les taux se recalculent depuis les lectures et les
annotations publiées, sans image."""
import hashlib
import importlib.util
import json
import re
from argparse import Namespace
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from rasterio import warp

from eolien import offsets, stopped
from eolien.engine import Engine
from eolien.fusion import diff
from eolien.selftest import selftest

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ["v120", "rc2", "rc3"]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def published(name):
    return json.loads((ROOT / "results" / name).read_text())


def test_world_exam(tmp_path):
    a = Namespace(lectures=ROOT / "results/monde_lectures.csv", sorties=VERSIONS, jugements=[ROOT / "data/monde_jugements.csv"], out=tmp_path)
    script("42_world_exam").bilan(a)
    new, old = json.loads((tmp_path / "bilan.json").read_text()), published("monde_bilan.json")
    for v in VERSIONS:
        assert new[v].pop("intervalle_95") == pytest.approx(old[v].pop("intervalle_95"), abs=2e-3)  # calculé par simulation
    assert new == old
    exam = published("monde_1.3.0rc2.json")["taux"]  # le bilan redonne le verdict de l'examen
    assert all(new[v][k] == exam[v][k] for v in exam for k in ("acceptees", "suspects", "tirage", "taux", "lieux_en_erreur"))


def test_world_exam_again(tmp_path):
    """La 1.6.0 sur les photos du même essai, avec les 47 cas jugés pour elle."""
    seen = [ROOT / "data/monde_jugements.csv", ROOT / "data/monde_jugements_1.6.0.csv"]
    script("42_world_exam").bilan(Namespace(lectures=ROOT / "results/monde_lectures.csv", sorties=["v120", "rc2", "v160"], jugements=seen, out=tmp_path))
    new, old = json.loads((tmp_path / "bilan.json").read_text())["v160"], published("monde_1.6.0.json")["v160"]
    assert new.pop("intervalle_95") == pytest.approx(old.pop("intervalle_95"), abs=2e-3)
    assert new == old


def test_close_up_exam(tmp_path):
    a = Namespace(lectures=ROOT / "results/gros_plan_lectures.csv", jugements=[ROOT / "data/gros_plan_jugements.csv"], vides=None, out=tmp_path)
    script("45_close_up_exam").bilan(a)
    new, old = json.loads((tmp_path / "bilan.json").read_text()), published("gros_plan_bilan.json")
    old.pop("vides")  # sorties non publiées
    assert new["repechees"].pop("intervalle_95") == pytest.approx(old["repechees"].pop("intervalle_95"), abs=2e-3)
    assert new == old


def test_close_up_again():
    """L'option --close-up refaite avec la 1.6.0 : chaque machine repêchée a son annotation publiée."""
    q, old = pd.read_csv(ROOT / "results/gros_plan_1.6.0.csv"), published("gros_plan_1.6.0.json")
    eye = pd.concat([pd.read_csv(ROOT / f"data/gros_plan_jugements{k}.csv") for k in ("", "_1.6.0")])
    assert script("45_close_up_exam").redone(q) == old["repechees"] and len(q) == old["acceptees"]["toutes"]["apres"] - old["acceptees"]["toutes"]["avant"]
    assert len(q.merge(eye[eye.etat == "ok"], on=["file", "id", "azimut"])) == len(q) and (q.annotation == "1.6.0").sum() == 29


def test_find_pairs(tmp_path):
    """Deux règles pour « eolien find » : le bilan se refait depuis les annonces jugées, et la règle d'avant est bien celle de l'outil."""
    s, r = script("84_find_pairs"), ROOT / "results"
    assert s.bilan(Namespace(annonces=r / "find_annonces.csv", positions=r / "find_positions.csv", surface=r / "find_surface.json", jugements=None, out=tmp_path)) == published("find_regles.json")
    from eolien.search import vouched
    for pairs in ({0: (0.95, 80), 1: (0.9, 85), 2: (0.5, 160)}, {0: (0.95, 80), 1: (0.9, 85), 2: (0.9, 160)}, {2: (0.5, 160)}, {}):
        assert s.before(pairs) == vouched(pairs)
    assert s.after({0: (0.95, 80), 1: (0.9, 85), 2: (0.9, 160)}) == {0, 1}


def test_open_exam():
    new, old = script("57_open_exam").bilan(pd.read_csv(ROOT / "results/libre_lectures.csv")), published("libre_bilan_1.5.0.json")
    for v in ("avant", "apres"):
        assert new["erreurs"][v].pop("intervalle_95") == pytest.approx(old["erreurs"][v].pop("intervalle_95"), abs=2e-3)
    assert new == old


def test_blockers():
    """Ce qui bloque : les chiffres de docs/blocages.md se refont depuis les fichiers publiés."""
    new, old = script("61_blockers").bilan(), published("blocages.json")
    assert new["en_marche"].pop("intervalle_95") == pytest.approx(old["en_marche"].pop("intervalle_95"), abs=0.5)  # tirage au sort
    assert new == old


def test_france_lost_machines():
    """Machines disparues et accidents publics, refaits depuis les lectures publiées."""
    france = script("74_france")
    d, ok, places, again = france.load()
    old = published("france_bilan.json")
    assert (len(d), again) == (old["vues"], old["prises_republiees"])
    assert france.lost(d, places) == published("france_disparues.json")
    assert script("82_known_accidents").count(d) == published("france_accidents.json")
    again, side = published("france_relecture.json"), france.taught(places)
    seen = d.drop_duplicates(["parc", "m"])
    assert (len(seen), int(side.loc[list(zip(seen.parc, seen.m, strict=True))].sum())) == (again["zones_d_apprentissage"]["machines"], again["zones_d_apprentissage"]["dedans"])
    assert again["a_une_condition_pres"]["machines"] == 3  # à peine plus que le hasard, qui en donnerait une


def test_official_orders():
    """Les documents de l'État désignent bien les machines signalées ; à Santilly, la machine brûlée ne suit plus le vent."""
    d = pd.read_csv(ROOT / "results" / "france_lectures.csv.gz", dtype={"parc": str})
    lost = {(p["parc"], p["machine"]): p for p in published("france_disparues.json")["periodes"]}
    orders = pd.read_csv(ROOT / "data" / "arretes_georisques.csv", dtype={"parc": str})
    assert {(r.parc, r.machine) for r in orders.itertuples()} <= set(lost)
    metres = {}
    for r in orders.dropna(subset="x").itertuples():
        x, y = warp.transform("EPSG:4326", f"EPSG:{int(r.epsg)}", [lost[r.parc, r.machine]["lon"]], [lost[r.parc, r.machine]["lat"]])
        metres[r.commune] = round(float(np.hypot(x[0] - r.x, y[0] - r.y)))
    assert metres == {"Santilly": 1, "Donzère": 3}

    def seen(parc, photo):
        w = d[(d.parc == parc) & (d.photo == photo)]
        return w.set_index("m").lu.round()

    burnt = [seen("738_1", p) for p in ("SPOT.2020", "ORTHOPHOTOS2020", "SPOT.2021")]
    assert [w[3] for w in burnt] == [132, 133, 134] and np.isnan(seen("738_1", "SPOT.2022")[3])
    assert [w[4] for w in burnt] == [175, 55, 64]  # sa voisine, elle, suit le vent
    before, after = seen("712_1", "SPOT.2020"), seen("712_1", "SPOT.2021")
    others = after[before.dropna().index].drop(3)
    assert (after[3], len(others), others.min(), others.max()) == (207, 18, 74, 115)
    gone = seen("712_1", "SPOT.2022")
    assert list(gone.index[gone.isna()]) == [3]


def test_wallonia_and_mecklenburg():
    """Essais 14 et 15 : bilan, machines disparues et laser wallon refaits depuis les lectures publiées. Une seule machine remplit toutes les conditions ; quatre autres critères sont manqués."""
    more = script("78_more_countries")
    new, old = json.loads(json.dumps(more.bilan(added=False))), published("pays_bilan.json")
    assert old["critere_24"].pop("par_hasard") < 0.05 and new["critere_24"].pop("par_hasard") is None  # tirage au sort, trop long ici
    new["commande_livree"].pop("defauts_ajoutes"), old["commande_livree"].pop("defauts_ajoutes")
    assert new == old
    assert [(m["parc"], m["machine"]) for m in old["critere_24"]["machines"] if m["tenu"]] == [("049_0027_wl", 5)]
    assert json.loads(json.dumps(more.lost())) == published("pays_disparues.json")
    laser = published("pays_laser.json")
    assert json.loads(json.dumps(script("83_wallonia_laser").bilan())) == laser and not laser["critere_27"]["tenu"]


def test_suspect_in_wallonia():
    """Les réserves écrites sur la machine de Wallonie : elle penche encore sans sa voisine, moins depuis 2024, et le relief n'y est pour rien."""
    more = script("78_more_countries")
    slope = more.on_slopes()
    assert len(slope) == 10 and abs(slope.relief.mean()) < 0.15 and slope.relief.abs().max() < 0.9
    d = pd.read_csv(more.READINGS, dtype=dict(photo=str))
    ok = more.yearly().usable(more.dated(d))
    ok = ok[(ok.source == "wl") & (ok.parc.str.startswith("049_0027"))]
    mine = ok[ok.m == 5].set_index("photo").ecart_outil
    assert (len(mine), round(mine.mean(), 1), [round(v, 1) for v in mine[-3:]]) == (10, 13.0, [2.7, 9.8, 3.2])
    other = ok[ok.m == 7].ecart_outil
    assert (len(other), round(other.mean(), 1)) == (12, -11.2)
    read = d[(d.source == "wl") & (d.parc == "049_0027") & (d.statut == "ok")].pivot_table(index="photo", columns="m", values="lu").loc[mine.index]
    turn = np.exp(1j * np.radians(read[[3, 4, 6]]))
    apart = [diff(a, np.degrees(np.angle(np.nanmean(z)))) for a, z in zip(read[5], turn.to_numpy(), strict=True)]
    assert round(float(np.mean(apart)), 1) == 10.3  # face aux machines 3, 4 et 6, sans la voisine qui penche de l'autre côté


def test_google_earth():
    new = script("88_google_earth").bilan()
    assert new == published("google_earth_bilan.json")
    assert [q["ecart"] for q in new["dates"] if q["ecart"] is not None] == [10.0, 20.0] and new["verdict"] == "rien n'est tranché"
    other = script("88_google_earth").illinois()
    assert other == published("google_earth_illinois_bilan.json")
    assert (other["dates_utiles"], other["mediane"], other["verdict"]) == (6, -2.5, "démenti")


def test_united_states():
    """Le verdict publié, et les chiffres écrits sur Hoosier, depuis les lectures et le laser."""
    us, b, q = script("86_us_suspects"), published("usa_bilan.json"), pd.read_csv(ROOT / "results/usa_suspectes.csv")
    assert (int(q.suspecte.sum()), int(q.candidate.sum()), int(q.etablie.sum())) == (b["critere_29"]["suspectes"], b["critere_31"]["candidates"], b["critere_31"]["etablies"]) == (16, 336, 1)
    assert b["critere_30"]["machines"] == [3043402] and b["critere_30"]["a_hauteur_egale"] == [] and not b["critere_29"]["tenu"] and not b["critere_31"]["tenu"]
    d, t, laser = pd.read_csv(us.READINGS), pd.read_csv(us.MACHINES).set_index("id"), pd.read_csv(us.LASER)
    assert (len(d), int((d.lot < 3).sum())) == (205453, 205453) and laser.id.nunique() == 22358 and b["lots"]["1"]["machines"] + b["lots"]["2"]["machines"] == 18900
    photos, flights = us.closest(3027658, d, t, laser)
    assert len(photos) == 7 and -29.5 < min(photos.values()) < -28 and -12 < max(photos.values()) < -10 and len(flights) == 2


def test_indiana():
    assert script("89_indiana").juger() == published("indiana_bilan.json")


def test_stopped_in_france():
    """Essai 20 : le bilan se refait, l'éolienne établie est lue deux fois dans la même direction, et l'œil aussi."""
    stopped, old = script("91_stopped"), published("arretees_bilan.json")
    assert stopped.juger() == old
    assert (old["critere_35"], old["critere_36"], old["critere_37"]) == (True, False, "non mesuré")
    found = old["etablies"][0]
    d = pd.read_csv(ROOT / "results/france_lectures.csv.gz", dtype=dict(parc=str))
    d = d[(d.parc == found["parc"]) & d.photo.isin(["SPOT.2024", "SPOT.2025"])].set_index(["m", "photo"]).lu
    assert [round(d[(m, p)]) for m in (found["m"], 8) for p in ("SPOT.2024", "SPOT.2025")] == [41, 44, 209, 90]
    key = pd.read_csv(ROOT / "results/arretees_cle.csv", dtype=dict(parc=str)).merge(pd.read_csv(ROOT / "results/arretees_oeil.csv"), on="vignette")
    key = key[(key.parc == found["parc"]) & (key.m == found["m"])]
    assert sorted((key.direction - key.tour) % 360) == [43, 45]


def test_chile():
    """Essai 23 : l'éolienne du Chili, à gauche de ses voisines sur deux jeux d'images."""
    earth, old = script("88_google_earth"), published("google_earth_chili_bilan.json")
    assert json.loads(json.dumps(earth.south())) == old
    assert (old["verdict"], old["dates_utiles"], old["mediane"], old["a_gauche"]) == ("retrouvé", 7, -10.0, 7)
    e = script("94_chile_example").both()
    assert [len(e["cbers"][9]), round(float(np.median(e["cbers"][9])), 1), sum(v < 0 for v in e["cbers"][9])] == [19, -14.8, 18]
    assert [round(float(np.median(e[s][10]))) for s in ("cbers", "google_earth")] == [2, 12]


def test_brazil():
    """Essais 23 et 24 : la machine du Brésil n'est pas confirmée, et son changement de 2021 est manqué de peu."""
    old, new = published("google_earth_bresil_bilan.json"), published("bresil_bilan.json")
    assert json.loads(json.dumps(script("88_google_earth").south("bresil", 5, 1))) == old
    assert (old["verdict"], old["dates_utiles"], old["mediane"], old["a_gauche"]) == ("démenti", 7, -5.0, 4)
    assert json.loads(json.dumps(script("95_brazil_change").juger())) == new
    s, n = new["machine_5"], new["voisine_3"]
    assert (new["critere_45"], s["avant"], s["depuis"], s["n"], round(s["p"], 2), n["avant"], n["depuis"]) == (False, -0.1, 14.4, [4, 12], 0.02, -0.1, -2.9)
    both = [abs(q["ecart"] - q["outil"]) for q in s["dates"] if q["outil"] is not None]
    late = new["apres_coup"]["machines"]
    assert len(both) == 14 and max(both) < 7
    assert late["5"]["hasard"] < 0.001 and min(late[m]["hasard"] for m in "0134") > 0.4
    assert max(late["5"]["vent_du_nord"]["avant"]) == 5 and min(late["5"]["vent_du_nord"]["depuis"]) == 17.1


def test_danish_power():
    """Essai 27 : le tri publié se refait, et un saut de 15 % ajouté à une production bruitée se retrouve à sa date."""
    d, m, old = script("97_danish_power"), pd.read_csv(ROOT / "results/danemark_sauts.csv"), published("danemark_bilan.json")
    kept = d.keep(m.hasard.to_numpy(), m.saut.to_numpy())
    assert (kept == m.retenu).all() and [len(m), kept.sum(), (kept & (m.saut > 0)).sum()] == [old["machines"], old["retenus"], old["hausses"]] == [526, 89, 39]
    rng = np.random.default_rng(1)
    at, jump, p = d.one(0.04 * rng.normal(size=47) + 0.05 * np.sin(np.arange(47) / 12 * 2 * np.pi) + np.where(np.arange(47) >= 25, 0.14, 0), rng)
    assert abs(at - 25) <= 1 and abs(jump - 0.14) < 0.04 and p < 0.01


def test_danish_photos(tmp_path):
    """Essai 27, seconde étape : le bilan publié se refait depuis les lectures."""
    d, old = script("98_danish_photos"), published("danemark_photos_bilan.json")
    d.REPORT = tmp_path / "bilan.json"
    d.judge()
    assert json.loads(d.REPORT.read_text(encoding="utf-8")) == old
    assert old["hasard"] > 0.05 and not old["candidates"]
    p = {"pers:rotation_matrix": [1, 0, 0, 0, 1, 0, 0, 0, 1], "pers:perspective_center": [0, 0, 1000], "pers:interior_orientation": dict(pixel_spacing=[0.01], sensor_array_dimensions=[1000, 800], focal_length=100, principal_point_offset=[0, 0])}
    u, v = d.camera(p)[0]([10, 20, 0])  # 10 m à l'est et 20 m au nord, vu de 1 000 m : 10 m par mm de focale, soit 100 et 200 pixels
    assert abs(u - 599.5) < 1e-6 and abs(v - 199.5) < 1e-6


def test_state_files():
    """Essais 21 et 22 : les bilans se refont, et les trois éoliennes en panne regardent ailleurs que leurs voisines."""
    state, one = published("etats_bilan.json"), published("une_image_bilan.json")
    assert (state["critere_39"], state["critere_40"], state["accidents"]["jugeables"], state["arrets"]["jugeables"]) == ("non mesuré", "non mesuré", 9, 0)
    again = json.loads(json.dumps(script("93_one_image").juger()))
    assert again == {k: v for k, v in one.items() if k in again}
    assert (one["critere_41"], one["critere_42"], one["parcs_accidentes"], one["plus_apres"], one["moins_apres"], one["p"]) == (True, True, 29, 15, 3, 0.0038)
    assert [(round(r["outil"]), round(r["oeil"]), r["confirmee"]) for r in one["exemples"]] == [(172, 179, True), (303, 304, True), (289, 286, True)]
    late = one["apres_coup"]
    assert [late["oeil"][r][k] for r in ("de travers", "voisine") for k in ("moins_de_20", "lues", "sur")] == [17, 17, 22, 18, 19, 21]
    assert late["au_moins_une"][:2] == [9, 3] and [v[:2] for v in late["dates_decalees"].values()] == [[5, 6], [9, 2], [8, 11], [6, 4]]
    assert one["france"] == dict(lectures=74595, de_travers=2992)


@pytest.mark.parametrize("name", ["france", "pays"])
def test_blind_eye(name):
    """Contrôles à l'œil, à l'aveugle : les bilans se refont depuis une ligne par vignette, et chaque position est celle de la machine."""
    eye = script("80_blind_eye")
    seen, there = (pd.read_csv(ROOT / f"results/{name}_{k}.csv", dtype=dict(parc=str, photo=str)) for k in ("oeil", "presence"))
    assert json.loads(json.dumps(eye.directions(seen))) == published(f"{name}_oeil.json")
    assert json.loads(json.dumps(eye.states(there))) == published(f"{name}_presence.json")
    more = script("78_more_countries")
    known = pd.read_csv(ROOT / "results/france_machines.csv", dtype=dict(parc=str)) if name == "france" else more.dated(pd.read_csv(more.READINGS, dtype=dict(photo=str)))
    known = known.drop_duplicates(["parc", "m"]).set_index(["parc", "m"])
    for d in (seen, there):
        at = known.loc[list(zip(d.parc, d.machine, strict=True))]
        assert np.abs(at.lon.to_numpy() - d.lon).max() < 1e-4 and np.abs(at.lat.to_numpy() - d.lat).max() < 1e-4


def test_same_moment():
    """L'erreur sur du vrai satellite, par paires d'images prises à quelques minutes : docs/solutions.md se refait depuis une ligne par lecture."""
    new, old = script("62_same_moment").bilan(), published("moment_bilan.json")
    for a, b in zip(new["lignes"], old["lignes"], strict=True):
        assert a.pop("une_lecture_95") == pytest.approx(b.pop("une_lecture_95"), abs=0.5)  # tirage au sort
    assert new == old
    assert not old["triple_comparaison"]["a_un_degre_pres"]  # critère 7 manqué : méthode non utilisée
    laser = pd.read_csv(ROOT / "results/triple_lectures.csv")  # docs/exploitation.md : machine et ombre à plus de 30° l'une de l'autre
    laser = laser.dropna(subset=["rotor", "ombre"])
    split, wrong = np.abs(diff(laser.rotor.to_numpy(), laser.ombre.to_numpy())) > 30, np.abs(diff(laser.lu.to_numpy(), laser.laser.to_numpy())) > 30
    assert (split.sum(), wrong[split].sum()) == (48, 5) and 0.02 < wrong[~split].mean() < 0.03


def test_cbers():
    """Beaucoup de dates par machine, satellite à 2 m : parcs, critères, suspects et défauts ajoutés se refont depuis une ligne par lecture."""
    pytest.importorskip("pandas")
    c = script("63_cbers")
    c.DRAWS = 5
    new, old = c.bilan(), published("cbers_bilan.json")
    assert new["suspects"].pop("par_hasard") <= 1 and old["suspects"].pop("par_hasard") < 0.2  # tirage au sort
    assert new == old and len(old["suspects"]["trouves"]) == 2
    assert old["criteres"]["a_moins_de_20"] >= 0.8 and old["criteres"]["repetition_mediane"] > 3  # critère 4 tenu, critère 5 manqué


def test_cbers_rest():
    """Essai 25 : le bilan se refait depuis les lectures, sans les tirages au sort (six minutes), et aucune machine n'est retenue."""
    pytest.importorskip("pandas")
    new, old = script("96_cbers_rest").juger(), published("cbers_reste_bilan.json")
    assert new.pop("par_hasard") is None and old.pop("par_hasard") < 1
    assert new == old and old["machines_a_10_dates"] == 869 and not old["suspectes"]


def test_coarse_shadow():
    """Images grossières, VENµS et Sentinel-2 : les critères 1, 2, 3 et 6 se refont, et les deux échecs restent affichés."""
    pytest.importorskip("pandas")
    new, old = script("64_coarse_shadow").bilan(), published("grossier_bilan.json")
    assert json.loads(json.dumps(new)) == old
    assert old["critere_1"]["tenus"] < 5 and old["critere_3"]["hasard"] > 0.01  # manqués


def test_without_operator():
    """Relief, sillages, changement d'écart et garde-fous de « eolien offsets » : tout se refait depuis les lectures publiées, et les échecs restent affichés."""
    pytest.importorskip("pandas")
    new, old = script("65_without_operator").bilan(), published("sans_exploitant_bilan.json")
    assert json.loads(json.dumps(new)) == old
    first, second, every = old["essai_6"], old["essai_7"], old["ensemble"]
    assert first["critere_8"]["hasard"] < 0.01 < second["critere_8"]["hasard"]  # critère 8 tenu, puis manqué
    assert [s["tenu"] for s in first["critere_9"]] == [True, True] and not second["critere_9"]
    assert first["critere_10"]["retenus"] == second["critere_10"]["retenus"] == 0  # critère 10 manqué
    assert len(every["virage_retire_rotor_et_ombre_d_accord"]["alertes"]) < len(every["commande_livree"]["alertes"]) / 2


def test_wind_turn(tmp_path):
    """« eolien offsets » retire le virage du vent comme dans l'étude : sur les lectures publiées d'Amérique du Sud, les mêmes 19 machines, aux mêmes écarts."""
    w, old = script("65_without_operator"), published("sans_exploitant_bilan.json")["ensemble"]["virage_retire"]
    c = w.sibling("63_cbers")
    d = w.whole_farms(c, pd.concat([pd.read_csv(f) for f in (c.READINGS, c.OTHERS)], ignore_index=True)).drop(columns="id")
    alerts = []
    for name, g in d.groupby("parc"):
        files, who = [], g.astype(dict(m=str)).drop_duplicates("m").set_index("m")
        for t, day in g.groupby("t"):
            files.append(tmp_path / f"{name}_{t[:16].replace(':', '')}.csv")
            day.rename(columns=dict(m="id", statut="status", ecart_outil="deviation_deg", accord="site_support"))[["id", "lon", "lat", "status", "deviation_deg", "site_support"]].to_csv(files[-1], index=False)
        rows, _ = offsets.offsets(files)
        alerts += [dict(parc=who.case[r["id"]], machine=int(who.numero[r["id"]]), dates=r["dates"], ecart=round(r["offset_deg"], 1)) for r in rows if r["verdict"] == "écart persistant"]
    assert len(alerts) == 19 and sorted(alerts, key=str) == sorted(old["alertes"], key=str)


def test_yearly_photos():
    """Photos d'avion refaites chaque année, Pays-Bas et Flandre : critères 11 à 14, depuis une ligne par lecture. Les défauts et les sauts ajoutés, trop longs, ne sont pas refaits ici."""
    pytest.importorskip("pandas")
    new, old = json.loads(json.dumps(script("67_yearly_photos").bilan(added=False))), published("annuel_bilan.json")
    old.pop("test_regle_sur_cbers"), old["critere_14"].pop("sauts_ajoutes")
    for v in (*new["critere_12"].values(), *old["critere_12"].values()):
        v.pop("defauts_ajoutes", None)
    assert new == old


def test_example():
    """Le tableau de docs/exemple.md, retrouvé dans les lectures publiées de ce parc (essai 8), faites à part sur les mêmes photos."""
    pytest.importorskip("pandas")
    page = (ROOT / "docs/exemple.md").read_text(encoding="utf-8")
    d = pd.read_csv(ROOT / "results/annuel_lectures.csv").query("parc == '054_081'")
    good = d[(d.statut == "ok") & (d.accord >= offsets.MIN_SUPPORT) & (d.ecart_outil.abs() <= offsets.MAX_DEVIATION)]
    rows, _ = offsets.judge({m: list(g.ecart_outil) for m, g in good.groupby("m")}, d.groupby("m").size().to_dict())
    shown = re.findall(r"^\| \**(E\d\d)\** \| (\d+) \| \**([+−][\d,]+)°\** \| ± ([\d,]+)° \| ([^|]+) \|$", page, re.M)
    assert [m for m, *_ in shown] == [f"E{r['id'] + 1:02d}" for r in rows[:4]] == ["E10", "E21", "E07", "E22"]
    for r, (_, dates, offset, margin, verdict) in zip(rows, shown, strict=False):
        assert (r["dates"], r["verdict"]) == (int(dates), verdict)
        assert abs(r["offset_deg"] - float(offset.replace(",", ".").replace("−", "-"))) < 0.2 and abs(r["half_width_95_deg"] - float(margin.replace(",", "."))) < 0.1
    assert f"{(d.statut == 'ok').sum()} directions acceptées sur {len(d)}" in page


def test_germany():
    """Essai 26 : l'éolienne d'Allemagne sur Google Earth, critère 47."""
    pytest.importorskip("pandas")
    assert json.loads(json.dumps(script("88_google_earth").germany())) == published("google_earth_allemagne_bilan.json")


def test_penmanshiel():
    """Essai 30 : critères 58 à 60, depuis une ligne par machine et par année."""
    pytest.importorskip("pandas")
    s = script("101_farm_sensors")
    s.OUT = str(ROOT / "results/britanniques_")
    new = json.loads(json.dumps(s.closed(pd.read_csv(ROOT / "results/britanniques_annees.csv"))))
    assert new == published("britanniques_annees_bilan.json")
    assert [new[f"critere_{k}"]["tenu"] for k in (58, 59, 60)] == [False, True, True] and new["critere_58"]["a_gauche"] == 1


def test_british_farms():
    """Essai 29 : l'image face aux capteurs, critère 55, et le chiffre donné après coup."""
    pytest.importorskip("pandas")
    d, old = pd.read_csv(ROOT / "results/britanniques_ecarts.csv"), published("britanniques_bilan.json")
    ok, wide = d[d.comparable].ecart.abs(), d[d.nord_sur & (d.rotation <= 20)].ecart.abs()
    a, b = old["critere_55"], old["apres_coup"]["image_face_a_la_nacelle"]["rotation_20"]  # le fichier publié est arrondi au dixième, d'où la tolérance
    assert [len(ok), ok.median(), (ok < 10).mean()] == pytest.approx([a["comparables"], a["mediane"], a["a_moins_de_10"]], abs=0.06)
    assert [len(wide), wide.median(), (wide < 10).mean()] == pytest.approx([b["lectures"], b["mediane"], b["a_moins_de_10"]], abs=0.06)
    k = pd.read_csv(ROOT / "results/kelmarsh_laser.csv")
    assert round(k[k.sure].groupby("turbine").ecart.mean().median(), 1) == -4.4


def test_netherlands():
    """Essai 28 : les écarts aux voisines, depuis les lectures, et ce que valent les suspectes. Les tirages au sort ne sont pas refaits."""
    pytest.importorskip("pandas")
    s, old = script("99_netherlands"), published("pays_bas_bilan.json")
    e = pd.read_csv(s.GAPS)
    assert (len(e), old["criteres"]) == (old["ecarts"], {"51": True, "52": False, "53": False, "54": False})
    listed = pd.read_csv(s.LIST).set_index("m").nettete
    for m, q in e[e.m.isin(listed.index)].groupby("m"):
        assert round(s.both(q.ecart.to_numpy(), (q.genre == "laser").to_numpy()), 1) == listed[m]
    level = published("pays_bas_suspectes.json")["seuils"]["3"]
    assert level["trouvees"] == len(listed) == 17 and 12 < level["ecarts_ordinaires"] < 17


def test_large_farm():
    """Essai 31 : la méthode sur le parc inventé, puis les critères et le compte après coup, depuis une ligne par machine."""
    pytest.importorskip("pandas")
    s, old, late = script("105_large_farm"), published("grand_parc_bilan.json"), published("grand_parc_trimestres.json")
    t = pd.read_csv(ROOT / "results/grand_parc_machines.csv")
    new = json.loads(json.dumps(s.report(t, [2020, 2021], old["courbure"], old["girouette_pente"])))
    assert new == old and list(new["criteres"].values()) == [False, True, True]
    q = pd.read_csv(ROOT / "results/grand_parc_trimestres.csv", index_col=0)
    assert json.loads(json.dumps(s.lasting(q, late["courbure"]))) == late and len(late["stables"]) == 9
    fake = published("grand_parc_simulation.json")
    assert np.abs(np.subtract(fake["trouves"], fake["vrais_defauts"])).max() < 0.8 and fake["droites_retenues"] == 0


def test_penmanshiel_controls():
    """Essai 30, la cause : le côté tient dans les quatre calculs sans anémomètre, le témoin reste près de zéro, et l'anémomètre se trompe au parc témoin."""
    pytest.importorskip("pandas")
    r = script("107_anemometer_check").resume(pd.read_csv(ROOT / "results/britanniques_controles.csv"))
    for way in script("107_anemometer_check").WAYS:
        assert -5.6 <= r[way]["Penmanshiel"]["de"] <= r[way]["Penmanshiel"]["a"] <= -2.1 and -1.4 <= r[way]["Kelmarsh"]["de"] <= r[way]["Kelmarsh"]["a"] <= 0.3
        assert int(r[way]["Penmanshiel"]["a_gauche"].split()[0]) >= 97
    assert r["son propre anémomètre"]["Kelmarsh"]["de"] > 14 and r["inventé, défaut 0"]["Penmanshiel"]["de"] >= -0.4


def test_fine_images_and_sensors():
    """Les images fines sur les parcs à capteurs : le tableau publié, et l'arc balayé qui passe par le nord."""
    pytest.importorskip("pandas")
    d = pd.read_csv(ROOT / "results/images_fines_capteurs.csv")
    clear = d[d.nuages <= 20]
    assert clear.groupby("parc")[["tournent", "stables"]].agg(["size", "sum"]).to_numpy()[:, [0, 1, 3]].tolist() == [[18, 286, 20], [7, 25, 5], [7, 12, 3], [10, 99, 37]]
    assert clear.nlargest(2, "stables").utc.str[:10].tolist() == ["2019-10-11", "2023-06-15"]
    north = pd.DataFrame(dict(nac=[358.0, 2.0], nmin=[355.0, 1.0], nmax=[1.0, 4.0]))
    assert script("108_fine_images").swept(north) == pytest.approx(9)


def test_two_farms():
    """Essai 32 : critères refaits depuis une ligne par machine ; un défaut n'est nommé que s'il existe ; une nacelle au nord faux ne déplace pas le vent du parc."""
    pytest.importorskip("pandas")
    s, old = script("106_two_farms"), published("deux_parcs_bilan.json")
    for name, file in (("regle", "deux_parcs_machines"), ("apres_coup", "deux_parcs_apres_coup")):
        new = json.loads(json.dumps(s.report(pd.read_csv(ROOT / f"results/{file}.csv"))))
        assert new == {k: old[name][k] for k in new} and [v["tenu"] for v in new.values()] == [False, False, None, False]
        assert all(old[name][p]["force"]["ecart_ordinaire_pct"] > 10 * old[name][p]["force"]["effet_5_degres_pct"] for p in ("grece", "irlande"))
    fake = published("deux_parcs_simulation.json")
    assert all(set(fake[k]["seule"]["nommees"]) <= {"M0", "M1", "M2"} for k in ("bruit_0", "bruit_3", "bruit_6"))
    rng = np.random.default_rng(1)
    wind = rng.uniform(0, 360, 400)
    Y = (wind[:, None] + rng.normal(0, 2, (400, 7))) % 360
    Y[200:260, 3] = (Y[200:260, 3] + 120) % 360
    assert np.abs(s.G.cd(s.middle(Y), wind)).max() < 8


def test_yearly_laser(monkeypatch):
    """Les écarts lus sur ces photos, contrôlés au laser des Pays-Bas : critère 15."""
    pytest.importorskip("pandas")
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    assert json.loads(json.dumps(script("69_yearly_laser").bilan())) == published("annuel_laser_bilan.json")


def test_neighbours():
    """Comparer aux voisines : un vent qui tourne régulièrement est retiré en entier, une machine décalée est retrouvée, et les chiffres publiés se refont (sans leurs intervalles, tirés au sort)."""
    pytest.importorskip("pandas")
    n = script("70_neighbours")
    xy = np.random.default_rng(3).uniform(0, 4, (12, 2))
    gaps = np.repeat((xy @ [3.0, -2.0])[:, None], 6, 1) - 2
    assert np.abs(n.alone(xy, gaps)).max() < 1e-6
    gaps[4] += 12
    assert n.alone(xy, gaps)[4] == pytest.approx(12)
    assert np.isnan(n.alone(xy[:4], gaps[:4])).all()  # trop peu de machines ce jour-là
    new, old = json.loads(json.dumps(n.bilan(draws=20))), published("voisines_bilan.json")
    for part in (*new.values(), *old.values()):
        for by in (*part["gain_des_voisines"].values(), part["apres_coup"]["gain_sur_la_commande_livree"]):
            for v in by.values():
                v.pop("intervalle_95")
    assert new == old


def test_single_machine():
    """Une machine seule dans son image : ce que valent l'outil livré, la correction essayée et le conseil « photo prise à la verticale »."""
    pytest.importorskip("pandas")
    assert json.loads(json.dumps(script("71_single_machine").bilan())) == published("seule_bilan.json")


def test_pleiades_against_sensors():
    """Deux images Pléiades face aux capteurs de La Haute Borne : le bilan se refait depuis les écarts publiés, et la prise retenue est bien la plus proche de l'image."""
    d, prises, old = pd.read_csv(ROOT / "results/pleiades_haute_borne_ecarts.csv"), pd.read_csv(ROOT / "results/pleiades_haute_borne_prises.csv"), published("pleiades_haute_borne_bilan.json")
    assert json.loads(json.dumps(script("72_pleiades_sensors").resume(d))) == old and not old["critere_20"]
    lu = pd.read_csv(ROOT / "results/pleiades_haute_borne_lectures.csv").dropna(subset=["azimut_lu"])
    assert d.lu.tolist() == lu.azimut_lu.tolist() and d.turbine.tolist() == lu.turbine.tolist()
    for image, q in d.groupby("image"):
        p = prises[prises.utc.str[:4] == image[-4:]]
        kept = p[p.retenue].squeeze()
        assert kept.ecart_a_l_image_m == p.ecart_a_l_image_m.min() < 3 and (q.utc == kept.utc[:19].replace("T", " ")).all()


def test_aerial_photos_against_sensors():
    """Essai 12, deux vols face aux capteurs de La Haute Borne : le bilan se refait depuis les écarts, et les lectures sont celles publiées avant d'ouvrir les capteurs."""
    d, lu, old = pd.read_csv(ROOT / "results/photo_haute_borne_ecarts.csv"), pd.read_csv(ROOT / "results/photo_haute_borne_lectures.csv"), published("photo_haute_borne_bilan.json")
    assert json.loads(json.dumps(script("75_photo_sensors").resume(d))) == old and not old["critere_21"]
    assert d.lu.tolist() == lu.azimut_lu.tolist() and d.turbine.tolist() == lu.turbine.tolist() and (d.utc == lu.utc).all()


def test_haute_borne_was_misaligned():
    """Essai 13 : un défaut réel jusqu'à l'automne 2014, absent ensuite, par deux méthodes sans image ; et les images de l'époque, face aux nacelles immobiles, disent la même chose."""
    v, public = published("haute_borne_girouettes.json"), published("haute_borne_openoa.json")
    before, after = v["2014"], v["2016-2017"]
    assert v["critere_22"]["a"] == (before["intervalle_95"][1] < 0 and -15 <= before["moyenne"] <= -3) is True
    assert v["critere_22"]["b"] == (abs(before["moyenne"]) - abs(after["moyenne"]) >= 3 and v["critere_22"]["changement_95"][0] > 0) is True
    for r in v["reglages_essayes"]:  # le signe et la disparition ne dépendent d'aucun réglage, la taille si
        assert r["avant septembre 2014"]["intervalle_95"][1] < -1 < 0 <= r["depuis le 15 novembre 2014"]["moyenne"] < 2
    assert max(m["moyenne"] for t, m in v["par_deux_mois"].items() if t <= "2014-09") < -2 and min(m["moyenne"] for t, m in v["par_deux_mois"].items() if t > "2014-09") > -0.5
    assert all(m["intervalle_95"][1] < -5 for m in public["avant le 10 octobre 2014"]["machines"].values()) and all(m["defaut"] > 2 for m in public["depuis décembre 2014"]["machines"].values())
    spot, fine = pd.read_csv(ROOT / "results/scada_haute_borne_ecarts.csv"), pd.read_csv(ROOT / "results/pleiades_haute_borne_ecarts.csv")
    still = pd.concat([d.assign(year=d[k].str[-4:]) for d, k in ((spot, "scene"), (fine, "image"))])
    still = still[(still.rotation_10min == 0) & ~((still.year == "2013") & (still.turbine == "R80790"))]  # à l'arrêt depuis trois mois
    assert still.groupby("year").ecart.agg(["size", "mean"]).round(1).to_dict() == {"size": {"2014": 3, "2015": 2, "2016": 4, "2017": 3}, "mean": {"2014": -7.0, "2015": -6.2, "2016": -2.0, "2017": 0.6}}


def test_yield_loss():
    """Ce que coûte un défaut : la perte grandit avec l'angle et l'exposant, et reste plus petite sur un an que sous la pleine puissance."""
    old = published("perte_annuelle.json")
    assert json.loads(json.dumps(script("68_yield_loss").bilan())) == old
    for site in old.values():
        assert all(0 < q["annee"] < q["puissance"] for v in site["perte"].values() for q in v.values())
        assert site["perte"]["5°"]["p = 1.4"]["annee"] < site["perte"]["10°"]["p = 1.4"]["annee"] < site["perte"]["10°"]["p = 3"]["annee"]


def test_weather_alone():
    """L'outil face à la météo seule, contre le laser : même vérité, mêmes machines."""
    pytest.importorskip("pandas")
    old = published("meteo_seule_bilan.json")
    assert script("66_weather_alone").bilan() == old
    assert old["ensemble"]["tous"]["meteo"]["mediane"] > 5 * old["ensemble"]["tous"]["outil"]["mediane"]


def test_laser_points_exam(tmp_path, monkeypatch):
    """Cinquième essai laser : le bilan se refait depuis une ligne par couple, et chaque machine d'examen a bien été tirée d'avance."""
    for d in ("results", "data"):
        (tmp_path / d).mkdir()
        for f in (ROOT / d).glob("laser_[jp]*.csv"):
            (tmp_path / d / f.name).symlink_to(f)
    monkeypatch.chdir(tmp_path)
    points = script("59_laser_points")
    points.bilan(Namespace(tirages=40))
    new, old = json.loads((tmp_path / "results/laser_points_bilan.json").read_text()), published("laser_points_bilan.json")
    assert old["criteres"] == new["criteres"] and all(old["criteres"].values())
    essais = [e for e, v in old.items() if isinstance(v, dict) and "principal" in v]
    assert {"seule", "complet", "monde", "ombre", "monde_complet"} <= set(essais)
    for e in essais:
        for k in ("principal", "hors_principal"):
            new[e][k].pop("intervalle_95"), old[e][k].pop("intervalle_95")  # calculé par simulation
            assert new[e][k] == old[e][k]
        assert new[e]["refus"] == old[e]["refus"]
    machines = pd.read_csv(ROOT / "data/laser_points_machines.csv")
    assert set(pd.read_csv(ROOT / "results/laser_points.csv").machine) <= set(machines.id[machines.role == "examen"])
    assert all(points.role(m.lon, m.lat) == (m.case, m.role) for m in machines.sample(200, random_state=0).itertuples())
    vraies = pd.read_csv(ROOT / "data/laser_points_orientations.csv")  # pour apprendre : ni examen, ni réserve
    assert set(vraies.machine) <= set(machines.id[machines.role == "apprentissage"]) and vraies.laser.between(0, 360).all()


def test_satellite_views():
    """Liste des vues satellite : un passage par machine, images de 2018 ou après, et celles de nos examens signalées pour ne pas apprendre dessus."""
    pd = pytest.importorskip("pandas")
    V = pd.read_csv(ROOT / "data/satellite_vues.csv", dtype={"passage": str})
    assert not V.duplicated(["machine", "passage"]).any() and V.finesse.between(0, 0.75).all() and (V.date.str[:4] >= "2018").all()
    assert set(V.licence) <= {"CC BY 4.0", "CC BY-NC 4.0"} and V.image.str.startswith("https://").all()
    assert (V.heure == "jour seulement").eq(V.source == "OpenAerialMap").all()  # ce site écrit une heure ronde inventée
    annotees = pd.concat([pd.read_csv(ROOT / f"data/real_labels_{n}.csv") for n in ("satellite", "oblique")]).catalog.astype(str)
    examinees = V[V.passage.isin(annotees) & (V.deja_examinee == 1)]
    assert len(examinees) > 50 and V.deja_examinee.isin([0, 1]).all()


@pytest.mark.parametrize("candidate", ["rc2", "rc3"])
def test_wind_bench(tmp_path, candidate):
    a = Namespace(lectures=ROOT / "results/vent_lectures.csv", sorties=["v120", candidate], jugements=ROOT / "data/vent_jugements.csv", temoins=20, wind=5.5, out=tmp_path)
    bench = script("38_wind_bench")
    bench.comparer(a)
    bench.taux(a)
    old = published(f"vent_1.3.0{candidate}.json")
    assert json.loads((tmp_path / "comparaison.json").read_text()) == old["comparaison"]
    assert json.loads((tmp_path / "taux.json").read_text()) == old["taux"]


@pytest.mark.parametrize("folder,protocol", [("src/eolien/weights", "protocole_libre.md"), ("models/monde", "protocole_monde.md")])
def test_networks_are_the_examined_ones(folder, protocol):
    text = (ROOT / "docs" / protocol).read_text()
    for name in ("hub", "yaw", "shadow_hub", "shadow_yaw"):
        assert f"| `{name}.onnx` | `{hashlib.sha256((ROOT / folder / f'{name}.onnx').read_bytes()).hexdigest()}` |" in text, name
    ok, report = selftest(Engine(ROOT / folder))
    assert ok, report


def test_margins_on_maxar():
    """Marges de la 1.4.0 sur les lectures Maxar acceptées : l'erreur commune aux deux lectures est la plus petite, par demi-degré, qui en couvre 90 %."""
    T = pytest.importorskip("pandas").read_csv(ROOT / "results/marges_maxar.csv")
    err = np.abs((T.lu - T.azimut + 90) % 180 - 90)

    def covered(d, common):
        return err[d.index] <= np.where(d.concordent, np.hypot(d.marge_avant, common), d.marge_avant)

    def fit(d):
        d = d[d.concordent]
        return next(c for c in np.arange(0, 12, 0.5) if covered(d, c).mean() >= 0.9)

    assert len(T) == 98 and fit(T) == 4.0 and round(covered(T, 0).mean(), 2) == 0.82
    held_out = np.concatenate([covered(q, fit(T[T.prise != p])) for p, q in T.groupby("prise")])
    assert round(held_out.mean(), 2) == 0.89


def test_margins_are_the_judged_ones(tmp_path):
    """Marges livrées : celles que donne la moitié « réglage », jugées sur l'autre moitié et contre le laser."""
    m, folder = script("58_margins"), ROOT / "src/eolien/weights"
    tuned, old, meta = published("marges_reglage.json"), published("marges_jugement.json"), json.loads((folder / "calibration.json").read_text())
    D, share = m.cases()
    fine, wide, _ = m.tune(D[D.part == "reglage"].reset_index(drop=True), share)
    assert meta["with_shadow"]["half_width_90"] == [wide, fine] == [tuned["moins_nettes"], tuned["nettes"]]
    m.DRAWS = 5  # les intervalles se tirent au sort ; seules les valeurs sont comparées
    new = m.juger(Namespace(models=folder, out=tmp_path / "jugement.json"))
    assert new["criteres"] == old["criteres"] and all(new["criteres"].values())
    assert new["monde"]["annotation_dans_la_marge"] == old["monde"]["annotation_dans_la_marge"]
    for k, v in old["monde"]["sans_le_bruit_de_l_oeil"].items():
        for when, groups in v["axe_vrai_dans_la_marge"].items():
            got = new["monde"]["sans_le_bruit_de_l_oeil"][k]["axe_vrai_dans_la_marge"][when]
            assert [q[0] for q in got.values()] == pytest.approx([q[0] for q in groups.values()], abs=2e-3)
    for k, v in old["estonie"].items():
        assert all(new["estonie"][k][when]["sous_la_marge"] == v[when]["sous_la_marge"] for when in ("avant", "apres"))


def test_margins_change_nothing_else():
    """Anciennes et nouvelles marges, mêmes scènes : directions, statuts et motifs identiques."""
    seen, other = script("58_margins").verifier(Namespace(models=ROOT / "src/eolien/weights"), scenes=4)
    assert len(seen) == 36 and not other and any(a != b for a, b in seen)


def test_known_offsets():
    """Essais 33 et 35 : un défaut imposé exprès. Le calcul retrouve celui qu'on fabrique, et les conclusions publiées suivent les chiffres."""
    pytest.importorskip("pandas")
    s, swiss, farm = script("109_known_offset"), published("suisse_defaut_impose.json"), published("smarteole_defaut_impose.json")
    rng = np.random.default_rng(0)
    vane, wind = rng.normal(-10, 8, 20000), rng.uniform(*s.WIND, 20000)
    fake = pd.DataFrame(dict(relative_wind_direction=vane, wind_speed=wind, power_output=wind ** 3 / 30 * np.exp(-0.06 * ((vane + 4) / 10) ** 2 + rng.normal(0, 0.05, 20000)), turbine_status=10.0, blade_pitch_deg=14.0))
    assert s.defect(s.useful(fake))[2] == pytest.approx(-6, abs=0.5)
    four, six = (swiss["periodes"][k]["change"] for k in ("4", "6"))
    assert four * six < 0 and [swiss[f"critere_{k}"] for k in (69, 70, 71)] == [False, True, False]
    assert farm["essais"]["15"]["signalee_decalee"] == 0.792 and [farm[f"critere_{k}"] for k in (76, 77, 78)] == [True, False, True]
    north = np.array([[359.0, 1, 0, 2, 358, 12, 0]])
    assert script("111_steered_machine").gaps(north)[0, 5] == pytest.approx(12)


@pytest.mark.parametrize(("name", "report"), [("110_danish_alerts", "danemark_alertes_bilan.json"), ("112_satellite_stopped", "satellite_arret_bilan.json"), ("113_judge_stopped", "danemark_commande_bilan.json"),
                                              ("114_judge_isolated", "satellite_isolees_bilan.json"), ("115_blocked_machines", "danemark_bloquees_bilan.json"), ("117_close_up_stopped", "satellite_gros_plan_bilan.json"),
                                              ("118_sentinel_stopped", "sentinel_arret_bilan.json")])
def test_stopped_and_gone_machines(name, report, tmp_path, monkeypatch):
    """Essais 34, 36, 37, 38 et 40 à 43 : les bilans publiés se refont à partir des lectures publiées, sans image."""
    pytest.importorskip("pandas")
    s = script(name)
    monkeypatch.setattr(s, "REPORT", tmp_path / report)
    s.judge()
    assert json.loads((tmp_path / report).read_text("utf-8")) == published(report)


@pytest.mark.parametrize("name,model,report", [("119_sentinel_spinning", "sentinel_tourne_modele.json", "sentinel_tourne_bilan.json"), ("120_sentinel_long_stops", "sentinel_mois_modele.json", "sentinel_mois_bilan.json"), ("121_sentinel_neighbours", "sentinel_voisines_modele.json", "sentinel_voisines_bilan.json")])
def test_sentinel_spinning(name, model, report, tmp_path, monkeypatch):
    """Essais 44 à 46 : le réglage et les bilans publiés se refont à partir des mesures publiées, sans image."""
    pytest.importorskip("pandas")
    s = script(name)
    monkeypatch.setattr(s, "MODEL", tmp_path / model)
    monkeypatch.setattr(s, "REPORT", tmp_path / report)
    s.regler()
    mine, theirs = json.loads((tmp_path / model).read_text("utf-8")), published(model)
    assert mine.get("poids") == pytest.approx(theirs.get("poids"), rel=1e-3, abs=1e-4) and mine["seuil"] == pytest.approx(theirs["seuil"], abs=1e-3)
    # le seuil réappris change de moins d'un millième d'un ordinateur à l'autre, et un mois de rodage tombe dessus : le bilan se refait avec le seuil publié
    (tmp_path / model).write_text(json.dumps(theirs), encoding="utf-8")
    s.juger()
    assert json.loads((tmp_path / report).read_text("utf-8")) == published(report)


def test_reversed_readings(tmp_path, monkeypatch):
    """Essai 47 : le bilan des lectures à l'envers se refait à partir des lectures publiées, sans image."""
    pytest.importorskip("pandas")
    s = script("122_nacelle_tail")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.juger()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("sens_bilan.json")


def test_german_stops(tmp_path, monkeypatch):
    """Essai 48 : le bilan se refait à partir des vues publiées, sans image."""
    pytest.importorskip("pandas")
    s = script("123_german_stops")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.juger()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("arrets_allemands_bilan.json")


def test_masts(tmp_path, monkeypatch):
    """Essai 49 : le bilan des mâts se refait à partir des mesures publiées, sans image."""
    pytest.importorskip("pandas")
    s = script("124_final_stops")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.juger()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("mats_bilan.json")


def test_askew_all_years(tmp_path, monkeypatch):
    """Essai 50 : le bilan des machines de travers toutes les années se refait sans image."""
    pytest.importorskip("pandas")
    s = script("125_danish_askew")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.judge()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("travers_bilan.json")


def test_german_askew(tmp_path, monkeypatch):
    """Essai 51 : le bilan des machines allemandes à compteur propre se refait sans image."""
    pytest.importorskip("pandas")
    s = script("126_german_askew")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.judge()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("allemagne_bilan.json")


def test_corrected_farm(tmp_path, monkeypatch):
    """Essai 52 : le parc au défaut corrigé, relu depuis les lectures publiées."""
    pytest.importorskip("pandas")
    s = script("127_corrected_farm")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    monkeypatch.setattr(s, "READINGS", tmp_path / "lectures.csv")
    s.main()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("parc_corrige_bilan.json")


def test_taiwan_askew(tmp_path, monkeypatch):
    """Essai 53 : le bilan de Taïwan se refait sans image."""
    pytest.importorskip("pandas")
    s = script("128_taiwan_askew")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.judge()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("taiwan_bilan.json")


def test_taiwan_meters(tmp_path, monkeypatch):
    """Essai 54 : le bilan se refait avec les lectures et les épisodes publiés."""
    pytest.importorskip("pandas")
    s = script("129_taiwan_meters")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.judge()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("taiwan_compteur_bilan.json")


def test_chile_unread_years(tmp_path, monkeypatch):
    """Essai 56 : le bilan se refait avec les lectures publiées."""
    s = script("131_chile_unread_years")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.judge()
    got = json.loads((tmp_path / "bilan.json").read_text("utf-8"))
    assert got == published("chili_2020_bilan.json")
    assert all(got[k] for k in ("132", "133", "134", "135"))
    assert (got["mediane"], got["a_gauche"], got["dates"]) == (-13.5, 36, 40)


def test_chile_public_papers(tmp_path, monkeypatch):
    """La machine du Chili est la SG39 du plan officiel, et son écart ne vient pas du vent qui tourne au passage du satellite."""
    s = script("133_chile_public_papers")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.judge()
    got = json.loads((tmp_path / "bilan.json").read_text("utf-8"))
    assert got == published("chili_documents_bilan.json")
    assert got["numeros"]["9"] == dict(numero="SG39", a_metres=6.7, suivante_a_metres=541)
    assert len({n["numero"] for n in got["numeros"].values()}) == 17 and max(n["a_metres"] for n in got["numeros"].values()) < 15
    assert [(got[k]["dates"], got[k]["mediane"], got[k]["a_gauche"]) for k in ("vent_stable", "tourne_a_gauche", "tourne_a_droite")] == [(9, -18.2, 8), (39, -13.1, 36), (11, -20.7, 10)]


def test_chile_causes(tmp_path, monkeypatch):
    """Essai 58 : la machine du Chili suit le vent, avec un écart fixe ; les autres causes laissent une autre trace."""
    pytest.importorskip("pandas")
    s = script("135_chile_causes")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.main()
    got = json.loads((tmp_path / "bilan.json").read_text("utf-8"))
    want = published("chili_causes_bilan.json")
    assert got["machine"] == want["machine"] and got["autres"] == want["autres"] and all(got[k] for k in ("139", "140", "141", "142"))
    assert (got["machine"]["suit"], got["machine"]["dispersion"], got["machine"]["par_an"]) == (1.04, 6.3, -0.14)
    assert sorted(q["dispersion"] for q in got["autres"].values())[:2] == [5.9, 6.4]  # la deuxième plus régulière des 17
    assert got["apres_coup_relief"]["face_aux_voisines_max"] == 0.2
    assert [q["passe_les_quatre"] for k, q in got["apres_coup_fausses_causes"].items() if k != "decalage_fixe"] == [0] * 4


def test_two_winds(tmp_path, monkeypatch):
    """Essai 57 : le bilan se refait, et la commande ne signale au Chili que la machine 9, par les deux vents."""
    pytest.importorskip("pandas")
    s = script("132_two_winds")
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.judge()
    got = json.loads((tmp_path / "bilan.json").read_text("utf-8"))
    assert got == published("deux_vents_bilan.json") and all(got[k] for k in ("136", "137", "138"))
    assert [(r["machine"], r["vents"]) for r in got["chili"]] == [(9, "tient par deux vents")]


def test_isolated_machines():
    """Essai 40 : les verdicts publiés suivent la règle des machines isolées, et les 9 nouvelles alertes sont toutes regardées."""
    d = pd.read_csv(ROOT / "results" / "satellite_isolees_verdicts.csv", dtype={"id": str})
    new = d[(d.sans_bloquees == stopped.ALERT) & (d["en_1.7.0"] != stopped.ALERT)]
    apart = (new.wind_from_deg - new.second_wind_from_deg + 180) % 360 - 180
    second = (new.yaw_deg - new.second_wind_from_deg + 180) % 360 - 180
    assert len(new) == 9 and (new.neighbours < stopped.OTHERS).all() and (apart.abs() <= stopped.AGREE).all() and (second.abs() >= stopped.OFF).all()
    assert (new.off_wind_deg.abs() >= stopped.OFF).all() and (new.off_wind_deg.abs() < stopped.FACING).all()
    got = published("satellite_isolees_bilan.json")
    assert (got["alertes_en_1_7_0"], got["alertes_sans_bloquees"], got["nouvelles_sans_bloquees"]) == (97, 106, dict(alertes=9, regardees=9, vraies=9))


def test_corrected_command(tmp_path, monkeypatch):
    """Essai 39 : le bilan se refait, et les verdicts publiés suivent la règle livrée."""
    pytest.importorskip("pandas")
    s = script("113_judge_stopped")
    s.second()
    monkeypatch.setattr(s, "REPORT", tmp_path / "bilan.json")
    s.judge()
    assert json.loads((tmp_path / "bilan.json").read_text("utf-8")) == published("danemark_corrigee_bilan.json")
    v = pd.read_csv(s.READ, dtype={"id": str})
    a = v[v.verdict == stopped.ALERT]
    far = a[["off_wind_deg", "off_neighbours_deg"]].abs()
    assert (a.wind_speed_ms >= stopped.WIND).all() and (far.off_wind_deg >= stopped.OFF).all() and (far.off_neighbours_deg >= stopped.NEXT).all() and (a.neighbours >= stopped.OTHERS).all()
    assert ((far.max(axis=1) < stopped.FACING) | (a.p_front >= stopped.SURE)).all() and v[v.verdict == stopped.UNJUDGED].reason.notna().all()


def test_stopped_command_follows_the_exam(tmp_path):
    """« eolien stopped » applique la règle de l'essai 37 : mêmes lectures jugées, mêmes alertes, mêmes voisines, quand le sens est certain."""
    pytest.importorskip("pandas")
    exam, told = script("112_satellite_stopped"), published("satellite_arret_bilan.json")
    d = pd.read_csv(exam.READ, dtype={"id": str}).merge(pd.read_csv(exam.PLACE, dtype={"id": str})[["file", "id", "timestamp", "lon", "lat"]], on=["file", "id"])
    d = d[d.apres_statut.eq("ok")]
    f = tmp_path / "lectures.csv"
    pd.DataFrame(dict(id=d.file + d.id, lon=d.lon, lat=d.lat, status="ok", yaw_deg=d.apres_lu, confidence=d.apres_conf, p_front=1, sense_from_context=False, acquired=d.timestamp, wind_from_deg=d.vent, wind_speed_ms=d.v)).to_csv(f, index=False)
    rows = stopped.load([f])
    assert stopped.set_wind(rows) == 0
    n = Counter(r["verdict"] for r in stopped.judge(rows))
    assert n[stopped.ALERT] + n[stopped.CHECK] + n[stopped.DOUBT] == told["alertes"] and sum(n.values()) - n[stopped.UNJUDGED] == told["jugeables"]
    assert (n[stopped.ALERT], n[stopped.DOUBT]) == (told["apres_coup"]["contredites_par_les_voisines"], told["apres_coup"]["tournees_comme_leurs_voisines"])
