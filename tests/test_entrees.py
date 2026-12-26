"""Fichiers et images tels que les clients les livrent : rien ne doit donner un résultat faux sans prévenir."""
import numpy as np
import pytest
from test_pipeline import HAS_MODELS

from eolien.pipeline import HIDDEN, hidden, process_scene, read_positions
from eolien.selftest import SCENE, make_scene

rasterio = pytest.importorskip("rasterio")
ONE = [dict(id="E07", lon=4.95, lat=48.45)]


@pytest.mark.parametrize("raw", [
    b"id,lon,lat\nE07,4.95,48.45\n",
    "\ufeffid,lon,lat\r\nE07,4.95,48.45\r\n".encode(),  # Excel, « CSV UTF-8 » : l'identifiant était perdu
    b"id;lon;lat\nE07;4,95;48,45\n;;\n",  # Excel en français, avec sa ligne vide
    "ID;Longitude;Latitude;Commune\nE07;4,95;48,45;Érize\n".encode("cp1252"),
    b"id\tlon\tlat\nE07\t4.95\t48.45\n",
    b'id,lon,lat\nE07,"4,95","48,45"\n',
])
def test_positions_de_tableur(tmp_path, raw):
    (tmp_path / "p.csv").write_bytes(raw)
    assert read_positions(tmp_path / "p.csv") == ONE


def test_positions_douteuses(tmp_path, caplog):
    f = tmp_path / "p.csv"
    f.write_text("lon,lat\n4.95,48.45\n")
    assert read_positions(f)[0]["id"] == "0" and "pas de colonne" in caplog.text
    for text, why in (("id,lon,lat\nA,4.95,48.45\nB,,48.45\n", "ligne 3"), ("id,x,y\nA,1,2\n", "colonnes lon et lat"), ("id,lon,longitude,lat\nA,1,1,2\n", "en double"), ("", "colonnes lon et lat")):
        f.write_text(text)
        with pytest.raises(ValueError, match=why):
            read_positions(f)


def alter(path, change, **profile):
    with rasterio.open(path) as d:
        a, p = d.read(), d.profile
    a = change(a)
    p.update(dtype=a.dtype, **profile)
    with rasterio.open(path, "w", **p) as d:
        d.write(a)


def read(path, truth, ids=None):
    return process_scene(path, [dict(id=ids or i, lon=lo, lat=la) for i, lo, la, _ in truth], s=SCENE)


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_nuage(tmp_path):
    """Trois machines sous un nuage : on ne conclut pas à leur absence. Six autres : rien ne change."""
    f, rng = tmp_path / "s.tif", np.random.default_rng(0)
    truth = make_scene(f)
    alter(f, lambda a: np.where(np.arange(a.shape[1])[None, :, None] < 660, rng.normal(225, 4, a.shape), a).clip(0, 255).astype("uint8"))
    rows, rep = read(f, truth)
    assert [r["status"] for r in rows] == ["review"] * 3 + ["ok"] * 6
    assert all(r["reasons"] == HIDDEN and r["yaw_deg"] is None for r in rows[:3]) and any("3 positions" in w for w in rep.warnings)


def test_sol_nu_n_est_pas_un_nuage():
    rng = np.random.default_rng(0)
    assert hidden(np.full((380, 380, 3), 215, np.uint8), 0.5)
    assert not hidden(np.full((380, 380, 3), 60, np.uint8), 0.5)  # eau sombre
    assert not hidden(np.full((380, 380, 3), (110, 150, 200), np.uint8), 0.5)  # sable
    assert not hidden(np.repeat(rng.integers(100, 200, (95, 95, 1)), 3, 2).repeat(4, 0).repeat(4, 1).astype(np.uint8), 0.5)  # sol clair et détaillé


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
@pytest.mark.parametrize("kind,void", [("uint8", 255), ("uint16", 65535), ("float32", float("nan")), ("float32", -9999.0)])
def test_bord_sans_donnees(tmp_path, kind, void):
    """Valeur « pas de données » autre que zéro : les machines de ce bord sont hors de l'image, pas absentes."""
    f = tmp_path / "s.tif"
    truth = make_scene(f)
    alter(f, lambda a: np.where(np.arange(a.shape[2])[None, None] > 1140, void, a.astype(kind)), nodata=void)
    rows, _ = read(f, truth)
    assert [r["status"] for r in rows] == ["ok", "ok", "outside"] * 3


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_identifiants_en_double(tmp_path):
    f = tmp_path / "s.tif"
    _, rep = read(f, make_scene(f, n=3), ids="A")
    assert any("plusieurs positions : A" in w for w in rep.warnings)
