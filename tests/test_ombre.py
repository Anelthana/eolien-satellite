"""Lecture de l'ombre : géométrie, puis rôle de second avis dans la chaîne."""
import dataclasses

import numpy as np
import pytest

from eolien.engine import MODELS
from eolien.fusion import diff
from eolien.pipeline import Settings, process_scene, shadow_plausible
from eolien.satsim import ground_projection, shadow_mask
from eolien.selftest import make_scene
from eolien.simulator import Turbine
from eolien.sun import shadow_shift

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
    e = np.array(shadow_shift(150, 45, 80))
    assert shadow_plausible(e, e) and shadow_plausible(1.8 * e, e) and shadow_plausible(e + [10, 5], e)
    assert not shadow_plausible(0.2 * e, e) and not shadow_plausible(-e, e) and not shadow_plausible(e + [40, 20], e)


def test_soleil_requis():
    assert Settings().sun_at(3, 48) is None and Settings(**SUN).sun_at(3, 48) == (150, 45)
    az, el = Settings(acquired="2020-04-25T10:27:00Z").sun_at(2.8, 49.84)
    assert 145 < az < 152 and 50 < el < 52
    with pytest.raises(ValueError):
        Settings(acquired="hier").check()


@pytest.mark.skipif(not HAS_SHADOW, reason="modèles d'ombre absents")
def test_l_ombre_confirme_et_denonce(tmp_path):
    """Deux machines dessinées à l'envers de leur ombre partent en vérification ; les autres sont confirmées."""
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
    assert [r["yaw_deg"] for r in off] == [r["yaw_deg"] for r in rows]  # l'ombre ne modifie jamais l'angle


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
