"""Seconde lecture en gros plan : elle repêche de petites machines, et ne touche jamais à une lecture acceptée."""
from dataclasses import replace

import pytest
from test_pipeline import HAS_MODELS

from eolien.fusion import diff
from eolien.pipeline import _rescued, process_scene
from eolien.selftest import SCENE, make_scene

pytest.importorskip("rasterio")
S = replace(SCENE, off_nadir=None, view_azimuth=None, hub_height=95.0, close_up=1.7)  # comme un client qui ne connaît ni la visée ni la hauteur


def test_une_seconde_chance_se_merite():
    r = dict(status="ok", shadow_yaw_deg=100.0, hub_height_m=45.0, confidence=0.95, machine_yaw_deg=105.0, machine_confidence=0.9)
    assert _rescued(r, S)
    assert _rescued(r | dict(machine_yaw_deg=280.0, machine_confidence=0.3), S)  # mât en treillis illisible, ombre nette
    for bad in (dict(status="review"), dict(shadow_yaw_deg=None), dict(hub_height_m=12.0), dict(confidence=0.85), dict(machine_yaw_deg=280.0)):
        assert not _rescued(r | bad, S)


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
@pytest.mark.parametrize("size", [0.24, 1.0])  # à 0,28, les réseaux de la 1.5.0 lisent tout du premier coup
def test_repeche_sans_rien_changer(tmp_path, size):
    f = tmp_path / "s.tif"
    truth = make_scene(f, size=size, seed=1, res=0.4)
    where = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    plain, _ = process_scene(f, where, s=replace(S, close_up=1.0))
    rows, _ = process_scene(f, where, s=S)
    for a, b in zip(plain, rows, strict=True):
        assert b == a if a["status"] == "ok" or not b["close_up"] else b["status"] == "ok"
    new = [(r, t) for r, t in zip(rows, truth, strict=True) if r["close_up"]]
    assert all(abs(diff(r["yaw_deg"], t[3])) < 15 for r, t in new)
    assert bool(new) == (size < 1)
    known, _ = process_scene(f, [w | dict(hub_height=100.0) for w in where], s=S)
    assert not any(r["close_up"] for r in known)  # annoncée grande : rien à gagner de plus près


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_gros_plan_sans_effet_est_dit(tmp_path):
    truth = make_scene(tmp_path / "s.tif", n=2)
    where = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    for s, why in ((replace(S, sun_azimuth=None, sun_elevation=None), "avec l'heure"), (replace(S, close_up=9.0), "trop grossière")):
        assert any("gros plan" in w and why in w for w in process_scene(tmp_path / "s.tif", where, s=s)[1].warnings)
    assert not any("gros plan" in w for w in process_scene(tmp_path / "s.tif", where, s=S)[1].warnings)
