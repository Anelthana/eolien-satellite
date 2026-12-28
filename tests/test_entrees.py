"""Fichiers et images tels que les clients les livrent : rien ne doit donner un résultat faux sans prévenir."""
import json
from dataclasses import replace

import numpy as np
import pytest
from test_pipeline import HAS_MODELS

from eolien import pipeline
from eolien.cli import main
from eolien.fusion import diff
from eolien.metadata import read_metadata
from eolien.pipeline import BLANK, HIDDEN, blank, hidden, process_scene, read_positions
from eolien.selftest import SCENE, make_scene
from eolien.sun import parse_time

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
    f.write_text("id,lon,lat\n1,4.95,48.45\n,4.96,48.45\n,4.97,48.45\nE4,4.98,48.45\nE4,4.99,48.45\n")
    assert [r["id"] for r in read_positions(f)] == ["1", "0", "2", "E4", "E4"] and "2 identifiants vides" in caplog.text and "plusieurs machines (dont « E4 »)" in caplog.text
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


def test_blanc_pur():
    """Un bord blanc est reconnu ; une pale saturée, une neige claire ou un blanc loin du centre, non."""
    ground = np.random.default_rng(0).integers(90, 140, (380, 380, 3)).astype(np.uint8)
    border, blade, far = ground.copy(), ground.copy(), ground.copy()
    border[:, 200:], blade[185:195, 100:280], far[:, 300:] = 255, 255, 255
    assert blank(border, 0.5) and not any(blank(im, 0.5) for im in (ground, blade, far, np.full((380, 380, 3), 240, np.uint8)))


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
@pytest.mark.parametrize("inside", [25, 40])
def test_bord_blanc_non_declare(tmp_path, inside):
    """Bord blanc que le fichier ne déclare pas, à 25 ou 40 m du mât : la machine cachée est « à vérifier », jamais absente."""
    from pyproj import Transformer
    f = tmp_path / "s.tif"
    truth = make_scene(f, bare=(2, 5, 8))  # sans ombre : rien ne la trahit
    with rasterio.open(f) as src:
        x, _ = Transformer.from_crs(4326, src.crs, always_xy=True).transform(truth[2][1], truth[2][2])
        edge = round((x - src.bounds.left - inside) / src.res[0])
    alter(f, lambda a: np.where(np.arange(a.shape[2])[None, None] > edge, 255, a).astype("uint8"))
    rows, rep = read(f, truth)
    assert [r["status"] for r in rows] == ["ok", "ok", "review"] * 3 and all(r["reasons"] in (BLANK, HIDDEN) for r in rows[2::3])
    assert any("une machine peut s'y trouver" in w for w in rep.warnings)


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_identifiants_en_double(tmp_path):
    f = tmp_path / "s.tif"
    _, rep = read(f, make_scene(f, n=3), ids="A")
    assert any("plusieurs positions : A" in w for w in rep.warnings)


@pytest.mark.parametrize("bad", ["2024-03-07", "20240307", "hier", "07/03/2024 17:32"])
def test_une_date_sans_heure_est_refusee(tmp_path, capsys, bad):
    """Lue comme minuit, elle placerait le soleil sous l'horizon : la faute est dite avant de lire la moindre scène."""
    with pytest.raises(ValueError, match="2024-03-07T17:32:00Z"):
        parse_time(bad)
    assert main(["run", "s.tif", "--positions", "p.csv", "--acquired", bad, "--out", str(tmp_path)]) == 2
    assert bad in capsys.readouterr().err and not list(tmp_path.iterdir())
    assert parse_time("2024-03-07T00:00:00Z").hour == 0  # minuit écrit noir sur blanc reste permis


def test_messages_sans_jargon(tmp_path, capsys):
    """Un fichier absent, un fichier d'autre chose ou des bandes mal écrites : une phrase en français, pas une erreur Python."""
    (tmp_path / "autre.csv").write_text("id,lon,lat\nA,1,2\n")
    for args, said in ((["offsets", str(tmp_path / "rien.csv")], "fichier introuvable"), (["offsets", str(tmp_path / "autre.csv")], "eolien run"),
                       (["sheet", str(tmp_path / "s.report.json")], "fichier introuvable")):
        assert main(args) == 2 and said in capsys.readouterr().err
    with pytest.raises(FileNotFoundError):
        main(["-v", "offsets", str(tmp_path / "rien.csv")])  # avec --verbose, l'erreur complète
    for bands in ("4;3;2", "rouge", "1,2", "0", "3,2,0"):
        with pytest.raises(SystemExit):
            main(["run", "s.tif", "--bands", bands, "--out", str(tmp_path)])
        assert "4,3,2" in capsys.readouterr().err


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_bande_absente(tmp_path):
    truth = make_scene(tmp_path / "s.tif", n=1)
    with pytest.raises(ValueError, match="bande 5 demandée, l'image en a 3"):
        process_scene(tmp_path / "s.tif", [dict(id="A", lon=truth[0][1], lat=truth[0][2])], s=replace(SCENE, bands=(5, 3, 2)))


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_image_a_palette(tmp_path):
    """Des pixels qui sont des numéros de couleur se lisent comme l'image d'origine."""
    truth = make_scene(tmp_path / "s.tif")
    with rasterio.open(tmp_path / "s.tif") as src:
        im, profile = src.read().astype(int), src.profile | dict(count=1, photometric="PALETTE")
    code = im[0] * 6 // 256 * 36 + im[1] * 6 // 256 * 6 + im[2] * 6 // 256  # 6 x 6 x 6 couleurs
    with rasterio.open(tmp_path / "p.tif", "w", **profile) as dst:
        dst.write(code.astype("uint8"), 1)
        dst.write_colormap(1, {k: (k // 36 * 43 + 21, k // 6 % 6 * 43 + 21, k % 6 * 43 + 21, 255) for k in range(216)})
    plain, coded = (read(tmp_path / f, truth)[0] for f in ("s.tif", "p.tif"))
    assert [r["status"] for r in coded] == [r["status"] for r in plain]
    assert np.median([abs(diff(a["yaw_deg"], b["yaw_deg"])) for a, b in zip(plain, coded, strict=True)]) < 3


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_images_tres_fines_par_petits_paquets(tmp_path, monkeypatch):
    """À 5 cm par pixel, une vignette pèse 43 Mo : plus l'image est fine, plus les paquets sont petits, sans changer la lecture."""
    truth, sizes, look = make_scene(tmp_path / "s.tif"), [], pipeline._look
    plain, _ = read(tmp_path / "s.tif", truth)
    monkeypatch.setattr(pipeline, "FINE", 1.4)  # l'image de 0,5 m compte alors pour très fine
    monkeypatch.setattr(pipeline, "_look", lambda *a, **k: sizes.append(len(a[5])) or look(*a, **k))
    again, _ = read(tmp_path / "s.tif", truth)
    assert sizes == [8, 1] and [r["status"] for r in again] == [r["status"] for r in plain]
    assert all(abs(diff(a["yaw_deg"], b["yaw_deg"])) < 0.01 for a, b in zip(plain, again, strict=True))


@pytest.mark.parametrize("text,when", [("20240307T173200Z", "17:32"), ("202403071732", "17:32"), ("202403071732001", "17:32"), ("2024-03-07 18:32 +01:00", "17:32"), ("2024-03-07T17:32:00z", "17:32")])
def test_dates_lues_sans_se_tromper(text, when):
    """La troisième est l'horodatage des noms de fichiers d'Airbus : Python le lisait 03:20."""
    assert f"{parse_time(text):%Y-%m-%d %H:%M}" == f"2024-03-07 {when}"


def test_listes_qui_perdraient_des_machines(tmp_path, caplog):
    """Guillemet jamais refermé, virgules partout, classeur Excel : la liste est refusée, avec l'endroit fautif."""
    f = tmp_path / "p.csv"
    for raw, why in ((b'id;lon;lat;note\nA;4,1;48,1;ok\nB;4,2;48,2;"en panne\nC;4,3;48,3;ok\n', "après la ligne 2"), (b"id,lon,lat\nE07,4,95,48,45\n", "ligne 2 : 5 valeurs pour 3 colonnes"), (b"PK\x03\x04...", "enregistrez-le en CSV")):
        f.write_bytes(raw)
        with pytest.raises(ValueError, match=why):
            read_positions(f)
    f.write_bytes("id\tlon\tlat\nE07\t4,95\t48,45\n".encode("utf-16"))  # « Texte Unicode » d'Excel
    assert read_positions(f) == ONE
    f.write_text("id,lon,lat\n,4.95,48.45\nB,5,48\n")
    assert [p["id"] for p in read_positions(f)] == ["0", "B"] and "1 identifiants vides" in caplog.text


def test_points_geojson(tmp_path, caplog):
    """L'identifiant de l'utilisateur est dans les propriétés ; celui que geopandas ajoute à côté n'est qu'un numéro de ligne."""
    f = tmp_path / "p.geojson"

    def points(*features):
        f.write_text("\ufeff" + json.dumps(dict(type="FeatureCollection", features=features)), encoding="utf-8")
        return read_positions(f)
    point = dict(type="Point", coordinates=[4.95, 48.45])
    for one in (dict(id="0", properties=dict(ID="E07"), geometry=point), dict(id="E07", properties=None, geometry=point), dict(properties=dict(Identifiant="E07"), geometry=dict(type="MultiPoint", coordinates=[[4.95, 48.45, 210.0]]))):
        assert points(one) == ONE
    assert not caplog.text and points(dict(properties={}, geometry=point))[0]["id"] == "0" and "pas de colonne" in caplog.text
    for bad, why in ((dict(type="Polygon", coordinates=[[[4, 48], [5, 48], [5, 49], [4, 48]]]), "Polygon"), (None, "aucune position")):
        with pytest.raises(ValueError, match=f"objet 2 : un point est attendu, trouvé {why}"):
            points(dict(geometry=point), dict(geometry=bad))
    f.write_text("{}")
    with pytest.raises(ValueError, match="pas un GeoJSON de points"):
        read_positions(f)


def test_la_fiche_d_une_autre_image(tmp_path):
    """Deux images dans un dossier, une seule fiche : elle ne sert qu'à celle dont elle porte le nom. Seule dans son dossier, une image renommée garde la sienne."""
    sheet = 'firstLineTime = 2024-03-28T10:30:00.1Z;\nmeanSunAz = 151.7;\nmeanSunEl = 41.8;\n'
    (tmp_path / "mars.IMD").write_text(sheet)
    (tmp_path / "aout.tif").touch()
    assert read_metadata(tmp_path / "aout.tif")[1] == "mars.IMD"
    (tmp_path / "mars.tif").touch()
    assert read_metadata(tmp_path / "mars.tif")[1] == "mars.IMD" and read_metadata(tmp_path / "aout.tif") == ({}, None)
    (tmp_path / "14JUL02-P2AS-01_P001.IMD").write_text(sheet)  # livraison en morceaux
    assert read_metadata(tmp_path / "14JUL02-P2AS_R1C2-01_P001.TIF")[1] == "14JUL02-P2AS-01_P001.IMD"
    assert any("mars.IMD" in w or "14JUL02" in w for w in pipeline.complete(pipeline.Settings(), tmp_path / "aout.tif", 5, 48)[2])
    assert not pipeline.complete(pipeline.Settings(acquired="2024-03-28T10:30:00Z"), tmp_path / "aout.tif", 5, 48)[2]


def test_ne_rien_ecraser(tmp_path, monkeypatch):
    """parc.tif et parc.csv dans le même dossier, « --out . » : le résultat remplaçait la liste de l'utilisateur."""
    monkeypatch.chdir(tmp_path)
    for name in ("parc.csv", "lot.csv"):
        (tmp_path / name).write_text("scene,positions\nparc.tif,parc.csv\n")
    for args in (["parc.tif", "--positions", "parc.csv"], ["--manifest", "lot.csv"]):
        with pytest.raises(SystemExit, match="remplacerait un fichier"):
            main(["run", *args, "--out", ".", "--overwrite"])
    assert (tmp_path / "parc.csv").read_text().startswith("scene,positions")


@pytest.mark.skipif(not HAS_MODELS, reason="modèles ONNX absents")
def test_visee_opposee_et_une_seule_machine(tmp_path):
    """Avec une seule machine, une visée annoncée à l'envers ne peut pas être démentie : la machine manquée est signalée, pas déclarée absente en silence."""
    truth = make_scene(tmp_path / "s.tif", n=1, view=(0.0, 0.45))
    s = replace(SCENE, off_nadir=22.6, view_azimuth=0.0, sun_azimuth=None, sun_elevation=None)
    rows, rep = process_scene(tmp_path / "s.tif", [dict(id="A", lon=truth[0][1], lat=truth[0][2])], s=s)
    assert rows[0]["status"] == "no_turbine" and any("--view-azimuth 180" in w for w in rep.warnings)
    rows, rep = process_scene(tmp_path / "s.tif", [dict(id="A", lon=truth[0][1], lat=truth[0][2])], s=replace(s, view_azimuth=180.0))
    assert rows[0]["status"] == "ok" and not any("azimut opposé" in w for w in rep.warnings)

