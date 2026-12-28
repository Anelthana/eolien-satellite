"""Essai 17 (scripts/85_united_states.py et 86_us_suspects.py) : le calcul, sur des machines inventées. Aucun téléchargement."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location("s" + name, SCRIPTS / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def us():
    return load("86_us_suspects")


def invent(us, bad, sheets=8, machines=12, dates=8, spread=6.0, turned=None, seed=0):
    """Des feuilles où chaque machine suit le vent du jour à ``spread`` degrés près. ``bad`` : {machine: défaut} ; ``turned`` : {machine: écart qui change de côté avec le vent}."""
    rng, rows, t = np.random.default_rng(seed), [], []
    for f in range(sheets):
        for m in range(machines):
            t.append(dict(id=100 * f + m, lon=-93 + 0.2 * f + 0.006 * (m % 4), lat=42 + 0.02 * (m // 4), feuille=f"{f}_{f}", voisines="", moyeu=80.0))
        for d in range(dates):
            wind = 60.0 + rng.uniform(-20, 20) + 180 * (d % 2)
            for m in range(machines):
                i = 100 * f + m
                gap = rng.normal(0, spread) + bad.get(i, 0) + (turned or {}).get(i, 0) * (1 if wind < 180 else -1)
                rows.append(dict(feuille=f"{f}_{f}", jour=f"20{10 + d}-07-01", id=i, statut="ok", lu=(wind + gap) % 360, ecart_outil=gap, accord=0.9))
    t = pd.DataFrame(t).set_index("id")
    return us.sheets(pd.DataFrame(rows), t), t


def test_un_defaut_ajoute_est_retrouve_a_sa_taille(us):
    farms, _ = invent(us, {5: 20.0, 307: -16.0})
    luck = us.by_luck(farms, draws=40)
    r, facts = us.suspects(farms, luck, draws=40)
    r = r.set_index("id")
    assert r.suspecte[5] and r.suspecte[307] and facts["suspectes"] == 2 and facts["par_hasard"] < 0.5
    assert abs(r.ecart[5] - 20) < 6 and abs(r.ecart[307] + 16) < 6


def test_sans_defaut_rien_n_est_suspect(us):
    farms, _ = invent(us, {}, seed=3)
    assert us.suspects(farms, us.by_luck(farms, draws=40), draws=40)[1]["suspectes"] == 0


def test_un_ecart_qui_change_de_cote_avec_le_vent_n_est_pas_un_exemple(us):
    farms, _ = invent(us, {5: 20.0}, turned={307: 20.0}, spread=3.0)
    verdict = {}
    for i, sheet in ((5, farms[0]), (307, farms[3])):
        k = int(np.searchsorted(sheet.ids, i))
        verdict[i] = us.checks(sheet, sheet.gaps, us.lasting(sheet.gaps, sheet.xy), k)
    assert verdict[5]["tenue"] and verdict[5]["meme_cote"] == 1.0
    assert not verdict[307]["tenue"]


def test_une_machine_en_amont_retire_la_date(us):
    farms, t = invent(us, {5: 20.0}, sheets=1, spread=3.0)
    t.loc[5, "voisines"] = "60 240"  # une voisine dans l'axe de chaque vent
    k = int(np.searchsorted(farms[0].ids, 5))
    sheet = us.Sheet("0_0", pd.DataFrame([dict(feuille="0_0", jour=d, id=int(i), lu=(w + g) % 360, ecart_outil=g) for i, row in zip(farms[0].ids, farms[0].gaps, strict=True) for d, w, g in zip(farms[0].days, farms[0].wind, row, strict=True)]), t)
    assert sheet.free[k].sum() < farms[0].free[k].sum() == 8
    assert not us.checks(sheet, sheet.gaps, us.lasting(sheet.gaps, sheet.xy), k)["tenue"]


def flight(machines, stamp="2018-03-01T10:{:02d}:00", survey="P"):
    return [dict(projet=survey, feuille="0_0", id=i, utc=stamp.format(k), azimut=a % 360, jeu=0.5) for k, (i, a) in enumerate(machines.items())]


def test_l_ecart_au_laser_se_compte_contre_les_voisines_du_meme_passage(us):
    _, t = invent(us, {}, sheets=1)
    d = pd.DataFrame(flight({0: 355.0, 1: 2.0, 2: 358.0, 3: 0.0, 4: 1.0, 5: 13.0, 6: 120.0}))
    e = us.deviations(d, t).set_index("id").ecart
    assert abs(e[5] - 13) < 1.5 and abs(e[1] - 2) < 2
    assert 6 not in e.index  # à 120° des autres : à l'arrêt ou mal mesurée
    twice = us.deviations(pd.concat([d, d.assign(projet="Q")]), t)
    assert (twice.passages == 1).all()  # le même vol, publié deux fois, compte une fois
    shaky = us.deviations(d.assign(jeu=np.where(d.id == 5, 9.0, 0.5)), t)
    assert 5 not in set(shaky.id)  # direction instable
    t.loc[[0, 1, 2, 3], "moyeu"] = 100.0  # il ne reste qu'une voisine de même hauteur
    assert 5 not in set(us.deviations(d, t, level=True).id) and 5 in set(us.deviations(d, t).id)
    late = us.deviations(pd.DataFrame(flight({0: 0.0, 1: 0.0, 2: 0.0, 5: 13.0}) + flight({3: 0.0, 4: 0.0}, "2018-03-01T14:{:02d}:00")), t)
    assert late.empty  # trop peu de voisines dans la demi-heure


def test_la_mesure_rapide_du_laser_est_celle_de_l_examen(us):
    """Un rotor de trois pales et sa nacelle, en points : même direction que ``fit`` de 49_laser_us_exam.py, et la bonne."""
    pytest.importorskip("scipy")
    exam, rng = load("49_laser_us_exam"), np.random.default_rng(2)
    for facing in (20.0, 200.0, 305.0):
        r, b = rng.uniform(1, 45, 240), np.radians(rng.choice([10, 130, 250], 240))
        blades = np.c_[r * np.sin(b), np.zeros(240), r * np.cos(b)]  # à droite, en avant, en haut
        nacelle = np.c_[rng.uniform(-1.5, 1.5, 80), rng.uniform(-9, 0, 80), rng.uniform(-1.5, 1.5, 80)]
        p, a = np.r_[blades, nacelle] + rng.normal(0, 0.1, (320, 3)), np.radians(facing)
        q = np.c_[p[:, 0] * np.cos(a) + p[:, 1] * np.sin(a), -p[:, 0] * np.sin(a) + p[:, 1] * np.cos(a), p[:, 2]]
        own = us.facing(q)
        assert abs(us.diff(own, facing)) < 2 and abs(us.diff(own, exam.fit(q, 0.0)["azimut"])) < 0.2


def test_les_candidates_du_laser_que_les_photos_etablissent(us):
    c = pd.DataFrame(dict(id=range(6), laser=[12, -12, 12, -9, 20, 10], ecart=[15.0, -14.0, -13.0, -2.0, 12.0, 6.0], hasard_photos=[0.001, 0.002, 0.999, 0.4, 0.003, 0.004]))
    c, level = us.settle(c)
    assert level == 0.004 and set(c[c.etablie].id) == {0, 1, 4}  # la 5 est du bon côté, mais de moins de 8°


def test_moyenne_et_intervalle_par_feuille(us):
    s = us.spread([10, 12, 8, 11], ["a", "a", "b", "c"])
    assert s["machines"] == 4 and s["feuilles"] == 3 and s["intervalle_95"][0] <= s["moyenne"] <= s["intervalle_95"][1]
    assert us.spread([], []) is None


def test_vers_ou_sont_les_voisines():
    u = load("85_united_states")
    lon, lat = np.array([-93.0, -93.0, -92.99, -92.9]), np.array([42.0, 42.009, 42.0, 42.0])  # une au nord, une à l'est, une trop loin
    assert u.beside(lon, lat)[0] == "0 90" and u.beside(lon, lat)[3] == ""


def test_les_deux_lots_ne_se_recoupent_pas():
    u = load("85_united_states")
    t = pd.read_csv(u.MACHINES)
    one, two = set(u.lot(t, 1)), set(u.lot(t, 2))
    assert not one & two and not (one | two) & u.TRIAL and len(one | two | u.TRIAL) == t.feuille.nunique()


def test_un_ecart_du_a_la_hauteur_ne_fait_pas_un_exemple(us):
    """Cinq machines hautes tournées de 12° face à cinq basses : l'écart d'une basse disparaît à hauteur égale ; celui d'une vraie mal alignée reste."""
    _, t = invent(us, {}, sheets=1, machines=12)
    t["moyeu"] = np.where(t.index < 6, 80.0, 100.0)
    az = {i: 0.0 if i < 6 else 12.0 for i in t.index}
    for wrong, kept in ((None, False), (2, True)):
        turn = {i: a - 15 * (i == wrong) for i, a in az.items()}
        d = pd.concat([pd.DataFrame(dict(id=list(turn), lu=[a % 360 for a in turn.values()], jour=f"201{y}-07-01")) for y in range(6)])
        flat = us.deviations(pd.DataFrame(flight({i: a % 360 for i, a in turn.items()})), t, level=True)
        got = us.same_height(pd.Series(dict(id=2, ecart=-12.0)), d, flat, t)
        assert got["hauteur_tenue"] is kept and got["dates_meme_hauteur"] == 6
