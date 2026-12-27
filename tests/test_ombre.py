"""Lecture de l'ombre : géométrie, puis rôle de second avis dans la chaîne."""
import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest

from eolien.engine import MODELS
from eolien.fusion import Interval, diff
from eolien.pipeline import FIELDS, Settings, _far, _finish, _intervals, process_scene, unusable_sun
from eolien.satsim import ground_projection, shadow_mask
from eolien.selftest import make_scene
from eolien.shadow import plausible, read
from eolien.simulator import Turbine
from eolien.sun import SunView, shadow_shift

ROOT = Path(__file__).parents[1]

HAS_SHADOW = (MODELS / "shadow_yaw.onnx").exists()
SUN = dict(sun_azimuth=150.0, sun_elevation=45.0, hub_height=80)


def test_projection_sur_sol_plat():
    """Une direction horizontale garde son azimut dans l'ombre ; la hauteur allonge à l'opposé du soleil."""
    M = ground_projection((150, 40))
    assert M[:, :2] == pytest.approx(np.eye(2))
    assert M @ [0, 0, 80] == pytest.approx(shadow_shift(150, 40, 80))


def test_projection_sur_pente():
    """Le point d'ombre est sur le sol et sur le rayon : soleil au sud, terrain qui monte vers le nord, ombre plus courte."""
    M = ground_projection((180, 30), (0.0, 0.1))
    n = (M @ [0, 0, 80])[1]
    assert 80 - n * np.tan(np.deg2rad(30)) == pytest.approx(0.1 * n)
    with pytest.raises(ValueError, match="ombre"):
        ground_projection((180, 5), (0.0, -0.2))


def test_ombre_dessinee_au_bon_endroit():
    t = Turbine(yaw=70, hub_h=80, radius=20, sun=(200, 40))
    M = ground_projection(t.sun)
    m = shadow_mask(t, 200, 0.5, -(M @ [0, 0, 80]), M)
    assert m[97:103, 97:103].min() > 0.5 and 0.01 < m.mean() < 0.2


def test_ombre_plausible():
    assert plausible(0, 80, 80) and plausible(-20, 60, 95) and plausible(10, 30, 95)
    assert not plausible(30, 80, 80) and not plausible(0, 10, 80) and not plausible(0, 200, 80)


@pytest.mark.parametrize("az,el", [(150, 45), (200, 25), (335, 65)])
def test_vue_depuis_le_soleil(az, el):
    """Un point à h mètres de haut arrive h mètres au-dessus du pied, au milieu de la vue, quelle que soit l'heure."""
    v = SunView(0.5, (300, 280), az, el, 95, 224, 0.8)
    e, n = shadow_shift(az, el, 60)
    assert v.ground(0, 60) == pytest.approx([300 + e / 0.5, 280 - n / 0.5])
    assert v.metres(v.pixel(12, 60)) == pytest.approx((12, 60))
    img = np.zeros((900, 900, 3), np.uint8)
    p = (np.array(v.ground(0, 95)) + [0, 0]).round().astype(int)
    if (p > 10).all() and (p < 890).all():
        img[p[1] - 3:p[1] + 4, p[0] - 3:p[0] + 4] = 255
        w = v.warp(img)[..., 0].astype(float)
        yy, xx = np.mgrid[:224, :224]
        assert ((w * xx).sum() / w.sum(), (w * yy).sum() / w.sum()) == pytest.approx((111.5, 111.5), abs=1.5)
    assert v.to_image(v.from_image(77.0)) == pytest.approx(77.0)


def test_recherche_a_trois_hauteurs():
    """Une petite machine est cherchée plus bas, une très grande plus haut ; celles déjà trouvées ne sont pas relues."""
    asked = []

    class Fake:
        def predict(self, imgs, gsd, kind):
            assert kind == "shadow_" and gsd == 0.8
            n = len(imgs)
            asked.append(n)
            seen = np.array([im[0, 0, 0] for im in imgs]) > 0
            P = np.zeros((n, 72))
            P[:, 6] = 1
            return dict(presence=np.where(seen, 0.9, 0.1), hub=np.full((n, 2), 111.5), probs=P)

    true = {0: 95.0, 1: 50.35, 2: 142.5, 3: -1.0}  # la dernière n'a pas d'ombre

    def make(i, h):
        return SunView(1.0, (0, 0), 150.0, 45.0, h, 224, 0.8), np.full((4, 4, 3), int(abs(h - true[i]) < 1), np.uint8)

    presence, found = read(Fake(), make, dict.fromkeys(true, 95.0))
    assert asked == [4, 3, 2] and sorted(found) == [0, 1, 2] and presence[3] == pytest.approx(0.1)
    assert [found[i]["height"] for i in range(3)] == pytest.approx([95, 50.35, 142.5])
    assert found[0]["yaw"] == pytest.approx(30 + 150 + 180 - 360)
    asked.clear()
    assert sorted(read(Fake(), make, dict.fromkeys(true, 95.0), insist={1})[1]) == [0, 1] and asked == [4, 1]
    assert read(Fake(), lambda i, h: None, {0: 95.0}) == ({}, {})


@pytest.mark.parametrize("gap,peak,doubt,width", [(5, 0.75, False, 6), (50, 0.75, True, 12), (50, 0.96, False, 12)])
def test_machine_et_ombre_en_desaccord(gap, peak, doubt, width):
    """Désaccord : il faut que l'une l'emporte nettement, et l'intervalle est alors celui d'une lecture seule."""
    same = type("Grille", (), {"transform": staticmethod(lambda lon, lat: (lon, lat))})  # grille orientée au nord vrai
    row = dict.fromkeys(FIELDS) | dict(id="A", lon=3.0, lat=48.0, presence=1.0, machine_yaw_deg=100.0, shadow_yaw_deg=100.0 + gap, shadow_presence=1.0,
                                       read_from="machine+ombre")
    P = np.zeros((1, 72))
    P[0, 20], P[0, 56] = peak, 1 - peak  # 100° contre 280°
    _finish([row], [0], P, {True: Interval([], [12]), False: Interval([], [6])}, Settings(min_sense=0.7), same, [])
    assert ("contredit son ombre" in row["reasons"]) == doubt and (row["status"] == "review") == doubt
    assert row["yaw_deg"] == pytest.approx(100, abs=1) and row["half_width_90_deg"] == width


def test_soleil_requis():
    assert Settings().sun_at(3, 48) is None and Settings(**SUN).sun_at(3, 48) == (150, 45)
    az, el = Settings(acquired="2020-04-25T10:27:00Z").sun_at(2.8, 49.84)
    assert 145 < az < 152 and 50 < el < 52
    with pytest.raises(ValueError):
        Settings(acquired="hier").check()


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
def test_l_ombre_confirme_et_denonce(tmp_path):
    """Deux machines dessinées à l'envers de leur ombre partent en vérification ; les autres réunissent les deux lectures."""
    truth = make_scene(tmp_path / "s.tif", odd=(2, 6))
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    s = Settings(off_nadir=18, view_azimuth=202, use_context=False, **SUN)
    rows, rep = process_scene(tmp_path / "s.tif", pos, s=s)
    assert not rep.warnings
    seen = [r for r in rows if r["shadow_yaw_deg"] is not None]
    assert len(seen) >= 7
    e = [abs(diff(r["shadow_yaw_deg"], next(t[3] for t in truth if t[0] == r["id"]))) for r in seen]
    assert np.median(e) < 6 and max(e) < 25
    for r in seen:
        assert ("contredit son ombre" in r["reasons"]) == (r["id"] in ("E2", "E6")), r["id"]
        assert r["status"] == "review" or r["id"] not in ("E2", "E6")
    off, _ = process_scene(tmp_path / "s.tif", pos, s=dataclasses.replace(s, use_shadow=False))
    assert all(r["shadow_yaw_deg"] is None for r in off)
    assert [r["yaw_deg"] for r in off] == pytest.approx([r["machine_yaw_deg"] for r in rows])  # la lecture directe reste consultable
    good = [i for i in range(9) if i not in (2, 6)]
    assert np.median([abs(diff(rows[i]["yaw_deg"], truth[i][3])) for i in good]) < 3
    assert {rows[i]["read_from"] for i in good} == {"machine+ombre"} and {r["read_from"] for r in off} == {"machine"}


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
def test_machine_sans_ombre(tmp_path):
    """Au soleil, tout mât a une ombre : une « machine » qui n'en a pas part en vérification. Sans ce contrôle, elle serait acceptée."""
    truth = make_scene(tmp_path / "s.tif", bare=(4,))
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    s = Settings(off_nadir=18, view_azimuth=202, use_context=False, **SUN)
    on, _ = process_scene(tmp_path / "s.tif", pos, s=s)
    off, _ = process_scene(tmp_path / "s.tif", pos, s=dataclasses.replace(s, use_shadow=False))
    assert [r["id"] for r in on if "aucune ombre" in r["reasons"]] == ["E4"] and on[4]["status"] == "review"
    assert on[4]["read_from"] == "machine" and off[4]["status"] == "ok"


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
def test_heure_fausse(tmp_path):
    """Soleil annoncé à 60° de sa vraie place : la chaîne prévient et s'en remet aux machines, au lieu de tout rejeter."""
    truth = make_scene(tmp_path / "s.tif")
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    rows, rep = process_scene(tmp_path / "s.tif", pos, s=Settings(off_nadir=18, view_azimuth=202, use_context=False, **SUN | dict(sun_azimuth=210.0)))
    assert any("heure de prise" in w for w in rep.warnings)
    good = [r for r, t in zip(rows, truth) if r["status"] == "ok" and abs(diff(r["yaw_deg"], t[3])) < 10]
    assert len(good) >= 7 and rep.counts.get("ok", 0) == len(good)


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
@pytest.mark.parametrize("elevation,word", [(-20.0, "couché"), (8.0, "hauteur"), (45.0, None)])
def test_ombre_non_lue_mais_annoncee(elevation, word):
    """Sans soleil utilisable, le contrôle par l'ombre disparaît : il faut le dire."""
    said = unusable_sun((150.0, elevation))
    assert said is None if word is None else word in said


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
def test_heure_impossible(tmp_path):
    truth = make_scene(tmp_path / "s.tif", n=3)
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    zone = pos[0]["lon"] / 15  # minuit solaire
    night = f"2024-03-20T{round(24 - zone) % 24:02d}:00:00Z"
    _, rep = process_scene(tmp_path / "s.tif", pos, s=Settings(acquired=night))
    assert any("soleil est couché" in w for w in rep.warnings)


def test_machine_lue_loin_de_sa_position():
    """Compté depuis l'endroit où le mât doit pencher ; signalé sans changer le statut, et jamais pour une machine sans azimut."""
    row = dict.fromkeys(FIELDS) | dict(status="ok", yaw_deg=10.0, hub_east_m=30.0, hub_north_m=0.0, reasons="")
    rows = [dict(row), row | dict(hub_east_m=75.0, reasons="écart au parc"), row | dict(hub_east_m=90.0, yaw_deg=None), dict.fromkeys(FIELDS)]
    said = _far(rows, (25.0, 0.0))
    assert [r["hub_offset_m"] for r in rows] == [5.0, 50.0, None, None]
    assert rows[0]["reasons"] == "" and rows[1]["reasons"] == "écart au parc ; machine lue à 50 m de sa position" and rows[1]["status"] == "ok"
    assert len(said) == 1 and _far(rows[:1], (25.0, 0.0)) == []


@pytest.mark.parametrize("folder", ["src/eolien/weights", "models/monde"])
def test_marges_livrees(folder):
    """La marge décroît avec la confiance et n'atteint jamais 15°, seuil de l'alerte « écart au parc » ; le gros plan a la sienne."""
    meta = json.loads((ROOT / folder / "calibration.json").read_text())
    usual, small = _intervals(meta)
    for kind in (True, False):
        w = usual[kind](np.linspace(0.7, 1, 500))
        assert (np.diff(w) <= 0).all() and 4 < w.min() and w.max() < Settings.deviation_alert
    assert small[True](0.95) == small[False](0.999) == 14.4
    if folder == "src/eolien/weights":  # une lecture seule n'est jamais annoncée plus fine que deux lectures qui concordent
        assert min(meta["half_width_90"]) >= min(meta["with_shadow"]["half_width_90"])


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
def test_une_machine_ne_compte_qu_une_fois(tmp_path):
    """Trois positions périmées à 25 m de vraies machines : la vraie garde sa lecture, l'autre part en vérification."""
    truth = make_scene(tmp_path / "s.tif")
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    old = [dict(id=f"vieux_{p['id']}", lon=p["lon"], lat=p["lat"] + d / 110950) for p, d in zip(pos[::3], (25, -25, 25), strict=True)]
    s = Settings(off_nadir=18, view_azimuth=202, use_context=False, **SUN)
    plain, clean = process_scene(tmp_path / "s.tif", pos, s=s)
    rows, rep = process_scene(tmp_path / "s.tif", old + pos, s=s)
    assert [r["status"] for r in rows[len(old):]] == [r["status"] for r in plain]
    assert not any(r["status"] == "ok" for r in rows[:len(old)])
    assert sum(r["reasons"].startswith("même machine que") for r in rows[:len(old)]) >= 2
    assert any("doublon" in w for w in rep.warnings) and not any("doublon" in w for w in clean.warnings)


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
def test_tres_grande_machine(tmp_path):
    """Moyeu à 144 m, rotor de 162 m : lue aussi bien, que sa hauteur soit donnée ou non."""
    truth = make_scene(tmp_path / "s.tif", size=1.8, n=3, view=(0.05, 0.1))
    for extra in ({}, dict(hub_height=144.0)):
        pos = [dict(id=i, lon=lo, lat=la) | extra for i, lo, la, _ in truth]
        rows, _ = process_scene(tmp_path / "s.tif", pos, s=Settings(use_context=False, sun_azimuth=150.0, sun_elevation=45.0))
        assert max(abs(diff(r["yaw_deg"], t[3])) for r, t in zip(rows, truth)) < 8
        assert all(r["read_from"] == "machine+ombre" and 125 < r["hub_height_m"] < 165 for r in rows)


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
def test_machine_masquee_retrouvee_par_son_ombre(tmp_path):
    """Machine invisible mais ombre nette : à vérifier, au lieu de « aucune éolienne »."""
    truth = make_scene(tmp_path / "s.tif", hidden=(4,))
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    # la lecture directe devine un peu la machine à travers son ombre (présence 0,96) : seuil relevé pour isoler la règle
    s = Settings(off_nadir=18, view_azimuth=202, use_context=False, low_presence=0.98, **SUN)
    on, _ = process_scene(tmp_path / "s.tif", pos, s=s)
    off, _ = process_scene(tmp_path / "s.tif", pos, s=dataclasses.replace(s, use_shadow=False))
    assert off[4]["status"] == "no_turbine"
    assert on[4]["status"] == "review" and "ombre nette" in on[4]["reasons"]
    assert abs(diff(on[4]["shadow_yaw_deg"], truth[4][3])) < 25
