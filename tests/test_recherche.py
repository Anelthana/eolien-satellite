"""Recherche sans liste de positions."""
import json
from dataclasses import replace

import numpy as np
import pytest
from pyproj import Geod
from test_pipeline import HAS_MODELS

from eolien.cli import main
from eolien.fusion import diff
from eolien.pipeline import process_scene, read_positions
from eolien.search import agree, find, settle, solve, spread, vouched
from eolien.selftest import SCENE, make_scene

needs_models = pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")


def gap(a, lon, lat):
    return Geod(ellps="WGS84").inv(a["lon"], a["lat"], lon, lat)[2]


def test_pied_et_hauteur_retrouves():
    """Soleil au sud-est à 45°, satellite au sud : un mât de 90 m, exactement ; puis un moyeu et une ombre qui ne vont pas ensemble."""
    foot, lean, cot, az = np.array([100.0, 200.0]), np.array([0.1, 0.4]), 1.0, 135.0
    hub, shade = foot + 90 * lean, foot + 90 * np.array([-1, 1]) / np.sqrt(2)
    base, h, off = solve(hub, shade, lean, cot, az)
    assert np.allclose(base, foot) and h == pytest.approx(90) and off < 1e-6
    assert solve(hub, shade + [30, 30], lean, cot, az)[2] > 15


def test_un_seul_candidat_par_machine():
    xy = np.array([[0, 0], [10, 0], [200, 0], [215, 5]], float)
    assert spread(xy, [0.5, 0.9, 0.8, 0.3]) == [1, 2]
    assert spread(np.zeros((0, 2)), []) == []


def test_paire_douteuse():
    """Une paire faible doit avoir la hauteur des machines nettes de la scène ; seule dans sa scène, elle passe, sauf si elle ne vaut rien."""
    clear = {0: (0.95, 80), 1: (0.9, 85)}
    assert vouched(clear | {2: (0.5, 160)}) == {0, 1} and vouched(clear | {2: (0.5, 75)}) == vouched(clear | {2: (0.9, 160)}) == {0, 1, 2}
    assert vouched({2: (0.5, 160)}) == {2} and vouched({2: (0.1, 160)}) == set() == vouched({})


def test_une_ombre_n_est_pas_une_machine():
    """Moyeux 0 et 1, chacun avec son ombre à 100 m. Le 2 est posé sur l'ombre du 0 ; le 3 prétend à l'ombre du 1 ; le 4 est isolé, sans ombre."""
    hubs = np.array([[0, 0], [500, 0], [5, 98], [560, 40], [900, 900]], float)
    shade = {0: (None, 80, 1.0, 1.0, np.array([0, 100.0])), 1: (None, 85, 1.0, 1.0, np.array([500, 100.0])),
             2: (None, 60, 5.0, 0.9, np.array([5, 170.0])), 3: (None, 120, 12.0, 1.0, np.array([503, 102.0]))}
    keep, sure = settle(hubs, np.array([1, 1, 0.9, 0.7, 0.8]), np.array([1, 1, 0.2, 1, 1]), shade, 15.0)
    assert sorted(keep) == [0, 1, 3, 4] and sure == {0, 1}


def test_la_hauteur_des_voisines_departage():
    """Deux machines de 70 m ; la seconde s'aligne un peu mieux avec l'ombre de la première, pour une hauteur de 160 m."""
    hubs = np.array([[0, 0], [100, -80], [900, 900]], float)
    own, other = (np.zeros(2), 72, 12.0, 1.0, np.array([50.0, 0.0])), (np.zeros(2), 160, 8.0, 1.0, np.array([-50.0, 72.0]))
    first = (np.zeros(2), 68, 7.0, 1.0, np.array([-50.0, 70.0]))
    assert agree({0: [(0.6, first)], 1: [(0.25, own), (0.35, other)]}, hubs)[1] is own
    assert agree({1: [(0.25, own), (0.35, other)], 2: []}, hubs) == {1: other}


@needs_models
def test_scene_sans_liste(tmp_path):
    """Neuf machines : toutes trouvées, sauf celle qui n'a pas d'ombre, à confirmer. Leurs azimuts se lisent ensuite sans autre aide."""
    truth = make_scene(tmp_path / "s.tif", bare=(4,), seed=2)
    rows, rep = find(tmp_path / "s.tif", s=SCENE)
    sure = [r for r in rows if r["confirmed"]]
    near = {i: min(sure, key=lambda r: gap(r, lon, lat)) for i, lon, lat, _ in truth if i != "E4"}  # noqa: B023
    assert len(sure) == 8 and rep["confirmed"] == 8 and rep["shadow_checked"] and not rep["warnings"]
    assert all(gap(near[i], lon, lat) < 10 and abs(near[i]["hub_height"] - 80) < 10 for i, lon, lat, _ in truth if i != "E4")
    assert any(gap(r, *truth[4][1:3]) < 10 and r["presence"] > 0.9 for r in rows if not r["confirmed"])
    out, _ = process_scene(tmp_path / "s.tif", [dict(near[i], id=i) for i in near], s=SCENE)
    yaw = {r["id"]: r["yaw_deg"] for r in out}
    assert np.median([abs(diff(yaw[i], t)) for i, _, _, t in truth if i in yaw]) < 3


@needs_models
def test_commande_find(tmp_path, capsys):
    truth, f = make_scene(tmp_path / "s.tif", n=3, crs="EPSG:4326"), str(tmp_path / "s.tif")
    sky = ["--sun-azimuth", "150", "--sun-elevation", "45", "--off-nadir", "16.3", "--view-azimuth", "202"]
    assert main(["find", f, "--out", str(tmp_path / "p" / "pos.csv"), *sky]) == 0
    rep, pos = json.loads(capsys.readouterr().out), read_positions(tmp_path / "p" / "pos.csv")
    assert rep["written"] == rep["confirmed"] == len(pos) == 3 and all("hub_height" in p for p in pos)
    assert all(min(gap(p, lon, lat) for p in pos) < 10 for _, lon, lat, _ in truth)
    # sans soleil, rien n'est confirmé : tout est gardé, et c'est dit
    assert main(["find", f, "--out", str(tmp_path / "q.csv")]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["confirmed"] == 0 and rep["written"] >= 3 and "soleil" in rep["warnings"][0]


@needs_models
def test_lecture_sans_liste(tmp_path, capsys):
    """« eolien run » sans positions : cherche, puis lit."""
    truth = make_scene(tmp_path / "s.tif", n=4, seed=6)
    assert main(["run", str(tmp_path / "s.tif"), "--out", str(tmp_path / "r"), "--sun-azimuth", "150", "--sun-elevation", "45"]) == 0
    res = json.loads(capsys.readouterr().out)
    assert res["counts"]["ok"] >= 3 and "4 éoliennes" in res["warnings"][-1]
    got = [f["properties"]["yaw_deg"] for f in json.loads((tmp_path / "r" / "s.geojson").read_text())["features"]]
    assert np.median([min(abs(diff(y, t[3])) for y in got) for t in truth]) < 4


@needs_models
def test_scene_vide(tmp_path):
    make_scene(tmp_path / "s.tif", n=0)
    rows, rep = find(tmp_path / "s.tif", s=replace(SCENE, off_nadir=None, view_azimuth=None))
    assert not any(r["confirmed"] for r in rows) and rep["km2"] == pytest.approx(0.81, abs=0.01)


@needs_models
def test_image_de_biais_sans_angle(tmp_path):
    """Vue à 16° sans que l'angle soit donné : moyeux et ombres ne s'alignent plus, et la recherche le dit."""
    make_scene(tmp_path / "s.tif", seed=2)
    rows, rep = find(tmp_path / "s.tif", s=replace(SCENE, off_nadir=None, view_azimuth=None))
    assert rep["confirmed"] >= 3 and any("prise de biais" in w and "--off-nadir" in w for w in rep["warnings"])
    assert np.median([r["misfit_m"] for r in rows if r["confirmed"]]) > 8
