"""Angle de visée retrouvé sur l'image, et réglages lus dans les métadonnées du fournisseur."""
import json

import numpy as np
import pytest
from test_pipeline import HAS_MODELS

from eolien.fusion import blend, diff, rotate, von_mises
from eolien.engine import decode_yaw
from eolien.lean import common_shift
from eolien.metadata import parse, read_metadata
from eolien.pipeline import Settings, complete, process_scene
from eolien.selftest import make_scene

DIMAP = """<?xml version="1.0"?><Dimap_Document><Dataset_Sources><Source_Identification><Strip_Source><IMAGING_DATE>2017-06-21</IMAGING_DATE>
<IMAGING_TIME>10:20:08.1Z</IMAGING_TIME></Strip_Source></Source_Identification></Dataset_Sources><Geometric_Data><Use_Area>
<Located_Geometric_Values><TIME>2017-06-21T10:20:07.0Z</TIME><LOCATION_TYPE>Top Center</LOCATION_TYPE><Solar_Incidences><SUN_AZIMUTH unit="deg">1</SUN_AZIMUTH>
</Solar_Incidences></Located_Geometric_Values><Located_Geometric_Values><TIME>2017-06-21T10:20:08.1Z</TIME><LOCATION_TYPE>Center</LOCATION_TYPE>
<Acquisition_Angles><AZIMUTH_ANGLE unit="deg">180.02</AZIMUTH_ANGLE><VIEWING_ANGLE unit="deg">-12.5</VIEWING_ANGLE>
<INCIDENCE_ANGLE_ALONG_TRACK unit="deg">-6.1</INCIDENCE_ANGLE_ALONG_TRACK><INCIDENCE_ANGLE_ACROSS_TRACK unit="deg">-13.6</INCIDENCE_ANGLE_ACROSS_TRACK></Acquisition_Angles>
<Solar_Incidences><SUN_AZIMUTH unit="deg">141.2</SUN_AZIMUTH><SUN_ELEVATION unit="deg">61.4</SUN_ELEVATION></Solar_Incidences>
</Located_Geometric_Values></Use_Area></Geometric_Data></Dimap_Document>"""


def test_inclinaison_commune():
    """Dix machines sur douze penchent pareil ; chacune voit aussi un leurre plus voyant, jamais au même endroit."""
    rng = np.random.default_rng(1)
    lean = np.array([30.0, -45.0])
    xy = np.stack([lean + rng.normal(0, 3, (12, 2)), rng.uniform(-70, 70, (12, 2))], 1)
    w = np.tile([0.6, 0.8], (12, 1))
    w[:2, 0] = 0
    m, votes, top, rival = common_shift(xy, w)
    assert np.hypot(*(m - lean)) < 3 and votes > 4 and top > 0.4 and top - rival > 0.15
    gone = np.concatenate([w, 0 * w]), np.concatenate([xy, xy])  # la moitié des positions n'ont plus de machine : même soutien
    assert common_shift(gone[1], gone[0])[2] == pytest.approx(top)
    assert common_shift(xy, 0 * w)[1] == 0


def test_reunir_deux_lectures():
    P, Q = von_mises(np.array([100.0, 100.0, 100.0]), 5.0), von_mises(np.array([104.0, 280.0, 250.0]), 5.0)
    yaw, conf = decode_yaw(blend(P, Q, [0.95] * 3, [0.95, 0.95, 0.0]))
    assert yaw[0] == pytest.approx(102, abs=0.5) and conf[0] > 0.99  # d'accord : entre les deux, plus sûr
    assert conf[1] < 0.6  # opposées et aussi nettes : rien n'est tranché
    assert abs(diff(yaw[2], 100)) < 0.5 and conf[2] > 0.9  # sans crédit, la seconde ne compte pas
    turned = decode_yaw(rotate(P, [33.0, 180.0, -100.0]))[0]
    assert np.abs(diff(turned, [133, 280, 0])).max() < 0.3 and turned.max() < 360


def test_metadonnees_des_fournisseurs(tmp_path):
    (tmp_path / "DIM_SPOT6_PMS_201706211020081_ORT_1.XML").write_text(DIMAP)
    d, name = read_metadata(tmp_path / "IMG_SPOT6_PMS_201706211020081_ORT_1_R1C1.TIF")
    assert name.startswith("DIM_") and d["acquired"].startswith("2017-06-21T10:20:08")
    assert (d["sun_azimuth"], d["sun_elevation"], d["off_nadir"]) == (141.2, 61.4, 12.5)
    assert d["view_azimuth"] == pytest.approx(293.8, abs=0.2)  # pas 180°, le sens du balayage : ces angles sont ceux de Pléiades le 24 juin 2014, où les mâts penchent bien vers l'est
    (tmp_path / "sans").mkdir()
    (tmp_path / "sans" / "DIM_A.XML").write_text(DIMAP.replace("INCIDENCE_ANGLE_ACROSS_TRACK", "AUTRE"))
    assert "view_azimuth" not in read_metadata(tmp_path / "sans" / "IMG_A_R1C1.TIF")[0]  # direction inconnue : rien, plutôt qu'une fausse
    (tmp_path / "v.IMD").write_text('BEGIN_GROUP = IMAGE_1\n\tfirstLineTime = 2023-06-16T17:37:23.12Z;\n\tmeanSunAz = 120.5;\n\tmeanSunEl = 65.2;\n\t'
                                    "meanSatAz = 180.1;\n\tmeanOffNadirViewAngle = 18.0;\nEND_GROUP")
    assert parse(tmp_path / "v.IMD")["off_nadir"] == 18.0
    (tmp_path / "p.json").write_text(json.dumps(dict(type="Feature", properties={"datetime": "2023-05-22 04:35:08Z", "view:off_nadir": 27.0, "view:azimuth": 3.8,
                                                                                  "view:sun_elevation": 173.4})))
    assert read_metadata(tmp_path / "p.tif")[0] == dict(acquired="2023-05-22T04:35:08+00:00", off_nadir=27.0, view_azimuth=3.8)  # hauteur absurde écartée
    (tmp_path / "x.json").write_text("{pas du json")
    assert parse(tmp_path / "x.json") == {} and read_metadata("s3://seau/scene.tif") == ({}, None) and read_metadata(tmp_path / "rien" / "a.tif") == ({}, None)


def test_deux_fichiers_qui_se_contredisent(tmp_path):
    """Un dossier qui contient deux livraisons : on ne devine pas laquelle est la bonne."""
    (tmp_path / "DIM_A.XML").write_text(DIMAP)
    (tmp_path / "DIM_B.XML").write_text(DIMAP.replace("2017-06-21", "2018-06-21"))
    assert read_metadata(tmp_path / "scene.tif") == ({}, None)
    assert "DIM_A.XML, DIM_B.XML" in complete(Settings(), tmp_path / "scene.tif", 3.0, 48.0)[2][0]  # et on le dit


def test_deux_fiches_de_la_meme_prise(tmp_path):
    """Un catalogue arrondit l'heure à la seconde, pas l'autre : même prise, la fiche la plus complète sert."""
    (tmp_path / "s.json").write_text(json.dumps({"datetime": "2024-04-10T10:37:00Z"}))
    (tmp_path / "s.IMD").write_text("firstLineTime = 2024-04-10T10:37:00.123456Z;\nmeanSatAz = 201.8;\nmeanOffNadirViewAngle = 17.9;\n")
    assert read_metadata(tmp_path / "s.tif")[1] == "s.IMD"
    name = "20240410_103700_ssc4_u0001"  # Planet : une fiche pour les images d'une même prise
    (tmp_path / f"{name}_metadata.json").write_text(json.dumps(dict(properties=dict(acquired="2024-04-10T10:37:00Z", view_angle=17.9, satellite_azimuth=201.8))))
    assert read_metadata(tmp_path / f"{name}_visual.tif")[1] == f"{name}_metadata.json"
    (tmp_path / "parc_metadata.json").write_text(json.dumps({"datetime": "2023-04-10T10:37:00Z"}))
    assert read_metadata(tmp_path / "parc_2024.tif")[1] != "parc_metadata.json"  # « parc » n'est pas le nom d'une prise


def test_ce_que_dit_l_utilisateur_l_emporte(tmp_path):
    f = tmp_path / "s.tif"
    (tmp_path / "s.json").write_text(json.dumps({"datetime": "2017-06-21T10:20:08Z", "view:off_nadir": 12.0, "view:azimuth": 100.0,
                                                 "view:sun_azimuth": 141.0, "view:sun_elevation": 61.0}))
    s, name, warn = complete(Settings(), f, 3.0, 48.0)
    assert name == "s.json" and s.off_nadir == 12.0 and s.acquired.startswith("2017-06-21") and not warn
    s, _, _ = complete(Settings(off_nadir=30, acquired="2020-04-25T10:27:00Z"), f, 3.0, 48.0)
    assert (s.off_nadir, s.view_azimuth, s.acquired, s.sun_azimuth) == (30, None, "2020-04-25T10:27:00Z", None)
    assert complete(Settings(use_metadata=False), f, 3.0, 48.0)[0].acquired is None
    (tmp_path / "s.json").write_text(json.dumps({"datetime": "2017-06-21T12:20:08Z", "view:sun_azimuth": 141.0, "view:sun_elevation": 61.0}))
    assert "incompatibles" in complete(Settings(), f, 3.0, 48.0)[2][0]  # heure locale prise pour de l'UTC


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
@pytest.mark.parametrize("n", [9, 1])
def test_sans_angle_de_visee(tmp_path, n):
    """À 39° d'obliquité et sans aucune métadonnée, le parc entier (ou la machine isolée) livre son inclinaison."""
    truth = make_scene(tmp_path / "s.tif", view=(0.0, 0.81), seed=3, n=n)
    pos = [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth]
    rows, rep = process_scene(tmp_path / "s.tif", pos, s=Settings(use_context=False, sun_azimuth=150.0, sun_elevation=45.0))
    e = np.array([abs(diff(r["yaw_deg"], t[3])) for r, t in zip(rows, truth)])
    assert (e < 10).sum() >= n - 1, e.round(1)
    assert not rep.warnings and np.hypot(rep.mast_lean_m[0], rep.mast_lean_m[1] - 65) < 10
