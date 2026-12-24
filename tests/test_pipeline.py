"""Chaîne de production : géométrie, fusion, et bout en bout sur une scène simulée."""
import csv
import json
import math

import numpy as np
import pytest

from eolien.engine import MODELS, decode_yaw, peaks, stretch, to_canonical
from eolien.fusion import CENTERS, NB, Interval, consensus, diff, resolve, von_mises, wind_prior
from eolien.pipeline import (Settings, contradicts_site, expected_shift, grid_to_true, group_sites, process_scene, read_positions, utm_epsg,
                             write)

rasterio = pytest.importorskip("rasterio")
HAS_MODELS = (MODELS / "yaw.onnx").exists()


def two_modes(yaw, share, sigma=4.0):
    return share * von_mises(yaw, sigma) + (1 - share) * von_mises(yaw + 180, sigma)


# --- fusion -----------------------------------------------------------------

def test_consensus_ignore_les_inversions():
    P = np.stack([two_modes(41 + e, s) for e, s in zip((-3, 0, 2, 4, -2, 1), (.9, .8, .3, .95, .7, .4))])
    mu, support = consensus(P)
    assert abs(diff(mu, 41)) < 3 and support > 0.6


def test_le_parc_leve_une_ambiguite():
    P = np.stack([two_modes(100, s) for s in (.95, .95, .9, .9, .95, .45)])
    yaw, _ = decode_yaw(P)
    assert abs(diff(yaw[5], 280)) < 2  # l'image seule se trompe de sens
    r = resolve(P, yaw)
    assert r["turned"].tolist() == [False] * 5 + [True] and abs(diff(r["yaw"][5], 100)) < 2


def test_le_parc_n_ecrase_pas_une_lecture_nette():
    """Machine réellement à contre-sens (arrêt, panne) : elle doit rester visible."""
    P = np.stack([two_modes(100, .97)] * 6 + [two_modes(280, .97)])
    r = resolve(P, decode_yaw(P)[0], wind=von_mises(100, 20))
    assert not r["turned"].any() and abs(diff(r["yaw"][6], 280)) < 2


def test_le_contexte_ne_deplace_jamais_l_angle():
    P = np.stack([two_modes(100, .97)] * 6 + [two_modes(70, .6)])
    yaw = decode_yaw(P)[0]
    out = resolve(P, yaw)["yaw"]
    assert np.all((np.abs(diff(out, yaw)) < 1e-9) | (np.abs(np.abs(diff(out, yaw)) - 180) < 1e-9))


def test_lecture_floue_qui_contredit_le_parc():
    """Cas réel SMV1 (SPOT 7, 25/04/2020) : 184° lus avec 0,62 de confiance, parc unanime à 49°."""
    s = Settings()
    assert contradicts_site(134.0, 1.0, 0.62, s)
    assert not contradicts_site(134.0, 1.0, 0.95, s)  # lecture nette : la machine peut vraiment être tournée
    assert not contradicts_site(134.0, 0.5, 0.62, s)  # parc divisé : pas une référence
    assert not contradicts_site(20.0, 1.0, 0.62, s)
    assert not contradicts_site(None, 0.0, 0.62, s)


def test_vent_faible_ignore():
    assert wind_prior(90, 2.0) is None and wind_prior(None, 9) is None
    assert CENTERS[wind_prior(90, 9.0).argmax()] == 90


def test_intervalle_couvre_au_moins_le_niveau():
    rng = np.random.default_rng(0)
    c = rng.random(6000)
    e = np.abs(rng.normal(0, 1 + 10 * (1 - c)))
    t = Interval.fit(c[:3000], e[:3000])
    assert 0.88 < (e[3000:] <= t(c[3000:])).mean() < 0.93
    assert np.all(np.diff(t.width) <= 0)


# --- géométrie --------------------------------------------------------------

@pytest.mark.parametrize("lon,lat", [(-101.9, 35.4), (174.9, -40.4), (36.5, 37.6), (3.0, 48.0)])
def test_nord_vrai(lon, lat):
    """Un azimut lu sur la grille puis corrigé doit égaler l'azimut géodésique."""
    from pyproj import Geod, Transformer
    t = Transformer.from_crs(4326, utm_epsg(lon, lat), always_xy=True)
    for az in (0, 73, 200):
        lon2, lat2, _ = Geod(ellps="WGS84").fwd(lon, lat, az, 50)
        (x0, y0), (x1, y1) = t.transform(lon, lat), t.transform(lon2, lat2)
        grid = math.degrees(math.atan2(x1 - x0, y1 - y0))
        assert abs(diff(grid - grid_to_true(t, lon, lat), az)) < 0.02


def test_decalage_oppose_au_satellite():
    e, n = expected_shift(Settings(off_nadir=45, view_azimuth=180, hub_height=100))  # satellite au sud
    assert abs(e) < 1e-6 and n == pytest.approx(100)


def test_regroupement_en_parcs():
    assert group_sites([3.0, 3.01, 3.02, 4.0], [48.0] * 4, 8).tolist() == [0, 0, 0, 1]


def test_hypotheses_de_moyeu():
    """Deux taches séparées donnent deux hypothèses, la plus lourde d'abord."""
    H = np.zeros((1, 40, 40))
    H[0, 12, 30], H[0, 25, 5] = 0.6, 0.3  # (ligne, colonne)
    xy, w = peaks(H)
    assert w[0] == pytest.approx([0.6, 0.3, 0.0])
    assert xy[0, 0] == pytest.approx([30.5 * 4 - 0.5, 12.5 * 4 - 0.5]) and xy[0, 1] == pytest.approx([5.5 * 4 - 0.5, 25.5 * 4 - 0.5])


@pytest.mark.parametrize("k", range(8))
def test_symetries_numpy(k):
    yaw = 35.0
    seen = (yaw - 90 * (k % 4)) % 360
    seen = -seen % 360 if k >= 4 else seen
    assert abs(diff(decode_yaw(to_canonical(von_mises(np.array([seen]), 5.0), k))[0][0], yaw)) < 1e-6


def test_etirement_16_bits():
    im = np.linspace(200, 3000, 300).reshape(10, 10, 3).astype(np.uint16)
    out = stretch(im)
    assert out.dtype == np.uint8 and out.min() == 0 and out.max() == 255


# --- entrées / sorties ------------------------------------------------------

def test_lecture_des_positions(tmp_path):
    c, g = tmp_path / "p.csv", tmp_path / "p.geojson"
    c.write_text("id,lon,lat\nA1,3.5,48.2\n")
    g.write_text(json.dumps(dict(type="FeatureCollection", features=[
        dict(type="Feature", properties=dict(id="A1"), geometry=dict(type="Point", coordinates=[3.5, 48.2]))])))
    assert read_positions(c) == read_positions(g) == [dict(id="A1", lon=3.5, lat=48.2)]
    c.write_text("x,y\n1,2\n")
    with pytest.raises(ValueError, match="lon et lat"):
        read_positions(c)


def make_scene(path, crs="utm", dtype="uint8", seed=0, n=9, res=0.5, view=(0.12, 0.3)):
    """Scène de 900 m : ``n`` éoliennes simulées d'azimuts connus. Renvoie [(id, lon, lat, azimut vrai)]."""
    import dataclasses

    import cv2
    from pyproj import Transformer
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, calculate_default_transform, reproject

    from eolien.satsim import _layers
    from eolien.simulator import Turbine
    rng, lon0, lat0 = np.random.default_rng(seed), 174.9, -40.4
    epsg = utm_epsg(lon0, lat0)
    fwd = Transformer.from_crs(4326, epsg, always_xy=True)
    x0, y0 = fwd.transform(lon0, lat0)
    N = int(900 / res)
    tr = from_origin(x0 - 450, y0 + 450, res, res)
    tex = cv2.GaussianBlur(rng.normal(0, 60, (N, N)).astype(np.float32), (0, 0), 3)
    img = np.clip(np.array([70, 95, 85], np.float32) + tex[..., None], 0, 255)
    truth, base = [], Turbine(yaw=0, hub_h=80, radius=45, view=view, sun=(150, 45), nacelle=(11, 3.8, 4))
    for i in range(n):
        x, y, yaw = x0 - 300 + 300 * (i % 3), y0 + 300 - 300 * (i // 3), float(rng.uniform(0, 360))
        t = dataclasses.replace(base, yaw=yaw, phase=float(rng.uniform(0, 120)))
        c, r, k = int((x - x0 + 450) / res), int((y0 + 450 - y) / res), int(280 / res / 2)
        sh, pre, al = _layers(t, 2 * k, res, (0, 0), dict(tower=190, bar=150, nacelle=170, hub=225, blade=235), (240, []), (-0.5, 0.87))
        s = np.s_[r - k:r + k, c - k:c + k]
        img[s] = img[s] * (1 - 0.6 * sh[..., None]) * (1 - al[..., None]) + pre[..., None]
        lon, lat = fwd.transform(x, y, direction="INVERSE")
        truth.append((f"E{i}", lon, lat, (yaw - grid_to_true(fwd, lon, lat)) % 360))
    img = cv2.GaussianBlur(img, (0, 0), 0.6).transpose(2, 0, 1)
    if dtype == "uint16":
        img = img * 11 + 300
    img, dst = img.astype(dtype), f"EPSG:{epsg}"
    if crs != "utm":
        t2, w, h = calculate_default_transform(dst, crs, N, N, *rasterio.transform.array_bounds(N, N, tr))
        out = np.zeros((3, h, w), dtype)
        reproject(img, out, src_transform=tr, src_crs=dst, dst_transform=t2, dst_crs=crs, resampling=Resampling.cubic)
        img, tr, dst = out, t2, crs
    with rasterio.open(path, "w", driver="GTiff", width=img.shape[2], height=img.shape[1], count=3, dtype=dtype, crs=dst, transform=tr) as d:
        d.write(img)
    return truth


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
@pytest.mark.parametrize("crs,dtype", [("utm", "uint8"), ("EPSG:4326", "uint8"), ("EPSG:3857", "uint16")])
def test_bout_en_bout(tmp_path, crs, dtype):
    """Même résultat quels que soient la projection et l'encodage de la scène."""
    truth = make_scene(tmp_path / "s.tif", crs, dtype)
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth] + [dict(id="loin", lon=170.0, lat=-40.0)]
    e0, e1 = truth[0], truth[1]
    pos.append(dict(id="vide", lon=(e0[1] + e1[1]) / 2, lat=(e0[2] + e1[2]) / 2))
    rows, rep = process_scene(tmp_path / "s.tif", pos, s=Settings(use_context=False))
    e = np.array([diff(r["yaw_deg"], t[3]) for r, t in zip(rows, truth)])
    assert np.median(np.abs(e)) < 3 and (np.abs(e) < 10).sum() >= 8, e.round(1)
    assert rows[-2]["status"] == "outside" and rows[-1]["status"] == "no_turbine"
    write(rows, rep, tmp_path / "out" / "s")
    g = json.loads((tmp_path / "out" / "s.geojson").read_text())
    assert len(g["features"]) == len(pos) == len(list(csv.DictReader(open(tmp_path / "out" / "s.csv"))))
    assert json.loads((tmp_path / "out" / "s.report.json").read_text())["counts"]["outside"] == 1


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_visee_tres_oblique(tmp_path):
    """À 39°, le moyeu est à 65 m du pied : il faut l'angle de visée pour le trouver."""
    truth = make_scene(tmp_path / "s.tif", view=(0.0, 0.81), seed=3)  # satellite au sud
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    rows, _ = process_scene(tmp_path / "s.tif", pos, s=Settings(off_nadir=39, view_azimuth=180, use_context=False))
    e = np.array([diff(r["yaw_deg"], t[3]) for r, t in zip(rows, truth)])
    assert (np.abs(e) < 10).sum() >= 8, e.round(1)
    assert abs(np.median([r["hub_north_m"] for r in rows]) - 65) < 12


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_un_echec_n_arrete_pas_le_lot(tmp_path, capsys):
    from eolien.cli import main
    truth = make_scene(tmp_path / "bon.tif", n=3)
    (tmp_path / "casse.tif").write_bytes(b"pas une image")
    (tmp_path / "p.csv").write_text("id,lon,lat\n" + "".join(f"{i},{lo},{la}\n" for i, lo, la, _ in truth))
    code = main(["run", str(tmp_path / "casse.tif"), str(tmp_path / "bon.tif"), "--positions", str(tmp_path / "p.csv"),
                 "--out", str(tmp_path / "r")])
    res = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert code == 1 and [r["ok"] for r in res] == [False, True] and (tmp_path / "r" / "bon.geojson").exists()
