"""Ce qui est annoncé tient : les réseaux du dépôt sont ceux qui ont été examinés, et les taux se recalculent depuis les lectures et les
annotations publiées, sans image."""
import hashlib
import importlib.util
import json
from argparse import Namespace
from pathlib import Path

import pytest

from eolien.engine import Engine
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


def test_close_up_exam(tmp_path):
    a = Namespace(lectures=ROOT / "results/gros_plan_lectures.csv", jugements=[ROOT / "data/gros_plan_jugements.csv"], vides=None, out=tmp_path)
    script("45_close_up_exam").bilan(a)
    new, old = json.loads((tmp_path / "bilan.json").read_text()), published("gros_plan_bilan.json")
    old.pop("vides")  # sorties non publiées
    assert new["repechees"].pop("intervalle_95") == pytest.approx(old["repechees"].pop("intervalle_95"), abs=2e-3)
    assert new == old


@pytest.mark.parametrize("candidate", ["rc2", "rc3"])
def test_wind_bench(tmp_path, candidate):
    a = Namespace(lectures=ROOT / "results/vent_lectures.csv", sorties=["v120", candidate], jugements=ROOT / "data/vent_jugements.csv", temoins=20, wind=5.5, out=tmp_path)
    bench = script("38_wind_bench")
    bench.comparer(a)
    bench.taux(a)
    old = published(f"vent_1.3.0{candidate}.json")
    assert json.loads((tmp_path / "comparaison.json").read_text()) == old["comparaison"]
    assert json.loads((tmp_path / "taux.json").read_text()) == old["taux"]


@pytest.mark.parametrize("folder,protocol", [("src/eolien/weights", "protocole_vent.md"), ("models/monde", "protocole_monde.md")])
def test_networks_are_the_examined_ones(folder, protocol):
    text = (ROOT / "docs" / protocol).read_text()
    for name in ("hub", "yaw", "shadow_hub", "shadow_yaw"):
        assert f"| `{name}.onnx` | `{hashlib.sha256((ROOT / folder / f'{name}.onnx').read_bytes()).hexdigest()}` |" in text, name
    ok, report = selftest(Engine(ROOT / folder))
    assert ok, report
