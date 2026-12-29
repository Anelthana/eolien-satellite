"""« eolien stopped » : machines de travers du vent."""
import csv
import importlib.util
import io
import json
import urllib.error
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from eolien import era5, stopped
from eolien.cli import main
from eolien.pipeline import FIELDS

NAMES = ["id", "lon", "lat", "status", "yaw_deg", "confidence", "p_front", "sense_from_context", "acquired", "wind_from_deg", "wind_speed_ms"]


def farm(path, yaws, wind=("", ""), hour="2024-03-07T10:32:00Z", **odd):
    """Un parc, une machine tous les 300 m. ``odd`` : {numéro de machine : colonnes à changer}."""
    with open(path, "w", newline="") as h:
        w = csv.DictWriter(h, NAMES)
        w.writeheader()
        for i, y in enumerate(yaws):
            w.writerow(dict(id=f"E{i}", lon=5 + 0.004 * i, lat=48, status="ok", yaw_deg=y, confidence=0.95, p_front=0.99999, sense_from_context="False", acquired=hour, wind_from_deg=wind[0], wind_speed_ms=wind[1]) | odd.get(f"E{i}", {}))
    return str(path)


def told(path):
    with open(path, encoding="utf-8") as h:
        return {r["id"]: r for r in csv.DictReader(h)}


def test_verdicts(tmp_path, capsys):
    """Une machine de travers est signalée ; tout ce qui n'est pas jugé a sa ligne et sa raison."""
    assert set(stopped.NEEDED) <= set(FIELDS)
    f = farm(tmp_path / "a.csv", [270, 275, 268, 90, 272, 90, 90, 90, ""], (270, 8), E5=dict(confidence=0.6), E6=dict(sense_from_context="True"), E7=dict(acquired=""), E8=dict(status="no_turbine"))
    assert main(["stopped", f, "--offline", "--out", str(tmp_path / "s.csv")]) == 0
    r, shown = told(tmp_path / "s.csv"), json.loads(capsys.readouterr().out)
    assert shown["sans_doute_a_l_arret"] == ["E3"] and shown["lectures"] == 9 and shown["verdicts"] == {stopped.ALERT: 1, stopped.UNJUDGED: 4, stopped.FINE: 4}
    assert (r["E3"]["verdict"], r["E3"]["neighbours"], r["E3"]["off_wind_deg"], r["E3"]["wind_source"]) == (stopped.ALERT, "5", "-180.0", "eolien run")
    assert "nette" in r["E5"]["reason"] and "par l'image" in r["E6"]["reason"] and "--acquired" in r["E7"]["reason"] and r["E8"]["reason"] == "aucune éolienne vue"


def test_lue_a_l_envers(tmp_path):
    """À l'opposé du vent, il faut un sens presque certain ; en travers, non."""
    f = farm(tmp_path / "a.csv", [270, 275, 268, 90, 85, 180], (270, 8), E3=dict(p_front=0.995), E5=dict(p_front=0.995))
    assert main(["stopped", f, "--offline", "--out", str(tmp_path / "s.csv")]) == 0
    r = told(tmp_path / "s.csv")
    assert [r[f"E{k}"]["verdict"] for k in (3, 4, 5)] == [stopped.CHECK, stopped.ALERT, stopped.ALERT] and "à l'envers" in r["E3"]["reason"]


def test_vent_faible_ou_douteux(tmp_path):
    """Vent faible : pas de verdict, mais une raison. Parc entier tourné pareil : c'est le vent qui est douteux. Machine seule : à vérifier."""
    calm = told_after(tmp_path, [270, 275, 90, 272], (270, 3))
    assert {r["verdict"] for r in calm.values()} == {stopped.UNJUDGED} and calm["E2"]["reason"] == "vent sous 5 m/s" and calm["E2"]["off_neighbours_deg"] == "178.0"
    assert {r["verdict"] for r in told_after(tmp_path, [90, 92, 88, 91], (270, 9)).values()} == {stopped.DOUBT}
    assert [r["verdict"] for r in told_after(tmp_path, [90], (270, 9)).values()] == [stopped.CHECK]


def told_after(tmp_path, yaws, wind, *args):
    f = farm(tmp_path / "x.csv", yaws, wind)
    assert main(["stopped", f, "--offline", "--out", str(tmp_path / "s.csv"), *args]) == 0
    return told(tmp_path / "s.csv")


def test_une_machine_ne_vote_qu_une_fois(tmp_path):
    """Trois photos de la même voisine dans la même minute ne font pas trois voisines, et une machine n'est pas sa propre voisine."""
    f = [farm(tmp_path / f"{k}.csv", [90, 270], (270, 8), hour=f"2024-03-07T10:32:0{k}Z") for k in range(4)]
    rows = stopped.load(f)
    stopped.set_wind(rows)
    assert {r["neighbours"] for r in stopped.judge(rows)} == {1}


def test_le_vent_donne_l_emporte(tmp_path, capsys):
    assert {r["verdict"] for r in told_after(tmp_path, [90, 92, 88], (270, 9), "--wind-from", "95", "--wind-speed", "7").values()} == {stopped.FINE}
    two = [farm(tmp_path / f"{d}.csv", [90], hour=f"2024-03-0{d}T10:00:00Z") for d in (1, 2)]
    out = ["--out", str(tmp_path / "s.csv")]
    for go, said in (([*two, "--wind-from", "95", "--wind-speed", "7"], "une fois par date"), ([two[0], "--wind-from", "95"], "vont ensemble"), ([two[0], "--wind-from", "95", "--wind-speed", "700"], "0 à 80")):
        assert main(["stopped", *go, *out]) == 2 and said in capsys.readouterr().err
    assert main(["stopped", two[0], "--offline", *out]) == 0 and told(tmp_path / "s.csv")["E0"]["reason"] == "vent inconnu"
    assert main(["stopped", two[0], "--out", two[0]]) == 2


class Reply(io.BytesIO):
    pass


def test_vent_par_internet(tmp_path, monkeypatch, capsys):
    """La demande est annoncée, n'envoie que le jour et la maille, et une panne du service donne une phrase, pas une erreur Python."""
    asked = []

    def answer(request, timeout):
        asked.append(request.full_url)
        if era5.NASA in request.full_url:
            raise urllib.error.HTTPError("", 404, "", {}, None)
        return Reply(json.dumps(dict(hourly=dict(wind_speed_100m=[8.0] * 24, wind_direction_100m=[350] * 12 + [10] * 12))).encode())

    monkeypatch.setattr(era5.urllib.request, "urlopen", answer)
    f, out = farm(tmp_path / "a.csv", [180, 0, 5], hour="2024-03-07T11:30:00Z"), ["--out", str(tmp_path / "s.csv")]
    assert main(["stopped", f, *out]) == 0
    r, err = told(tmp_path / "s.csv"), capsys.readouterr().err
    assert era5.SERVICE in err and "3 lecture(s)" in err and len(asked) == 2 and "latitude=48.0&longitude=5.0&" in asked[0] and "pas de second avis" in err
    assert float(r["E0"]["wind_from_deg"]) % 360 == pytest.approx(0, abs=0.2) and r["E0"]["wind_source"] == "ERA5" and r["E0"]["verdict"] == stopped.CHECK
    monkeypatch.setattr(era5.urllib.request, "urlopen", lambda *a, **k: Reply(json.dumps(dict(hourly=dict(wind_speed_100m=[None] * 24, wind_direction_100m=[None] * 24))).encode()))
    assert era5.open_meteo([(48.1, 5, datetime(2026, 12, 29, 10, tzinfo=UTC))]) == [None]
    naps = []
    monkeypatch.setattr(era5.time, "sleep", naps.append)
    for bad, tries in ((urllib.error.URLError("coupé"), 3), (TimeoutError(), 3), (urllib.error.HTTPError("", 429, "", {}, None), 3), (urllib.error.HTTPError("", 400, "", {}, None), 1)):
        def broken(*a, bad=bad, **k):
            raise bad
        naps.clear()
        monkeypatch.setattr(era5.urllib.request, "urlopen", broken)
        assert main(["stopped", f, *out]) == 2 and "--wind-from" in capsys.readouterr().err and len(naps) == tries - 1
    turns = iter([TimeoutError(), Reply(json.dumps(dict(hourly=dict(wind_speed_100m=[8.0] * 24, wind_direction_100m=[0] * 24))).encode()), urllib.error.HTTPError("", 404, "", {}, None)])

    def slow(*a, **k):
        if isinstance(x := next(turns), Exception):
            raise x
        return x
    monkeypatch.setattr(era5.urllib.request, "urlopen", slow)
    assert main(["stopped", f, *out]) == 0  # une lenteur passagère n'arrête pas tout


def test_mailles_du_vent(monkeypatch):
    """Cinquante mailles au plus par demande, chaque machine retrouve la sienne, la ligne de changement de date ne gêne pas."""
    sizes, naps = [], []

    def ask(day, cells):
        sizes.append(len(cells))
        return [dict(wind_speed_100m=[5 + la / 10] * 24, wind_direction_100m=[lo % 360] * 24) for la, lo in cells]

    monkeypatch.setattr(era5, "_ask", ask)
    monkeypatch.setattr(era5.time, "sleep", naps.append)
    when = datetime(2024, 3, 7, 23, 50, tzinfo=UTC)
    points = [(k * 0.25, 10 + k * 0.25, when) for k in range(70)] + [(0, 179.99, when)]
    got = era5.open_meteo(points)
    assert sorted(sizes) == [21, 50] and np.allclose([g[0] for g in got[:70]], [5 + k / 40 for k in range(70)]) and np.allclose([g[1] for g in got[:70]], [10 + k / 4 for k in range(70)])
    assert got[70][1] == pytest.approx(180) and not naps
    era5.open_meteo([(k * 0.25, 0, when) for k in range(300)] + [(k * 0.25, 9, when) for k in range(300)])  # le service gratuit refuse plus de 600 mailles par minute
    assert naps == [60]


def alone(tmp_path, yaws, blow, wind=(270, 8), **odd):
    """Verdicts d'un petit groupe quand la seconde météo dit ``blow``."""
    rows = stopped.load([farm(tmp_path / "s.csv", yaws, wind, **odd)])
    stopped.set_wind(rows)
    return {r["id"]: r for r in stopped.judge(rows, lambda points: [blow] * len(points))}


def test_machine_isolee(tmp_path):
    """Sans voisines, l'alerte demande qu'une seconde météo confirme le vent ; à l'opposé du vent, elle reste à vérifier."""
    assert alone(tmp_path, [160], (6, 280))["E0"]["verdict"] == stopped.ALERT
    for blow in ((6, 320), (3, 280), (6, 215), None):  # autre direction, trop faible, trop près de la machine, inconnue
        assert alone(tmp_path, [160], blow)["E0"]["verdict"] == stopped.CHECK, blow
    back = alone(tmp_path, [90], (6, 270))["E0"]
    assert back["verdict"] == stopped.CHECK and "derrière le mât" in back["reason"] and back["second_wind_from_deg"] == 270
    pair = alone(tmp_path, [160, 165], (6, 270))
    assert {r["verdict"] for r in pair.values()} == {stopped.CHECK} and "une voisine" in pair["E0"]["reason"]
    group = alone(tmp_path, [160, 165, 158, 162], (6, 270))
    assert {r["verdict"] for r in group.values()} == {stopped.CHECK} and "arrêtées ensemble" in group["E0"]["reason"]
    assert {r["verdict"] for r in alone(tmp_path, [160, 165, 158, 162], (6, 200)).values()} == {stopped.DOUBT}


def dated(tmp_path, seen, **odd):
    """Une machine seule, une ligne (direction, vent, vitesse) par mois."""
    rows = stopped.load([farm(tmp_path / f"{k}.csv", [y], (w, v), hour=f"2024-0{k + 1}-07T10:00:00Z", **(dict(E0=odd[f"d{k}"]) if f"d{k}" in odd else {})) for k, (y, w, v) in enumerate(seen)])
    stopped.set_wind(rows)
    return sorted(stopped.judge(rows), key=lambda r: r["acquired"])


def test_machine_bloquee(tmp_path, monkeypatch):
    """Règle essayée puis retirée (scripts/115_blocked_machines.py). Trois dates dans la même position pendant que le vent tourne : bloquée. Une date de moins, un vent constant ou un mouvement entre deux : non."""
    pytest.importorskip("pandas")
    path = Path(__file__).resolve().parents[1] / "scripts" / "115_blocked_machines.py"
    spec = importlib.util.spec_from_file_location("blocked115", path)
    study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)
    turning = [(100, 270, 8), (105, 100, 4), (98, 0, 4)]
    assert dated(tmp_path, turning)[0]["verdict"] == stopped.CHECK  # la commande, elle, ne compare pas les dates
    monkeypatch.setattr(stopped, "judge", lambda rows, second=None, judge=stopped.judge: study.judged(rows, second) if not rows or "same_position_dates" not in rows[0] else judge(rows, second))
    r = dated(tmp_path, [*turning, (200, 200, 8)])
    assert r[0]["verdict"] == stopped.ALERT and (r[0]["same_position_dates"], r[0]["same_position_from"], r[0]["same_position_to"]) == (3, "2024-01-07", "2024-03-07")
    assert r[1]["verdict"] == stopped.UNJUDGED and r[3]["verdict"] == stopped.FINE and not r[3]["same_position_dates"]
    for seen in ([(100, 270, 8), (105, 0, 4)], [(100, 270, 8), (105, 265, 8), (98, 275, 8)], [(100, 270, 8), (200, 180, 4), (98, 0, 4), (99, 0, 4)], [(100, 270, 8), (105, 100, 4), (98, 0, 2)]):
        assert not any(q["same_position_dates"] for q in dated(tmp_path, seen)), seen
    assert not dated(tmp_path, [(100, 270, 8), (105, 100, 4), (98, 0, 4)], d2=dict(lon=5.002))[0]["same_position_dates"]  # même nom, autre machine
    assert not dated(tmp_path, [(100, 270, 8), (105, 100, 4), (98, 0, 4)], d2=dict(sense_from_context="True"))[0]["same_position_dates"]


def test_second_avis(monkeypatch):
    """Une demande par maille et par jour ; moyennes de l'heure ; un jour pas encore publié (-999) ne donne rien."""
    urls = []

    def reply(request, timeout):
        urls.append(request.full_url)
        bad = "20240308" in request.full_url
        return Reply(json.dumps(dict(properties=dict(parameter={k: {f"20240307{h:02d}": -999 if bad else v[h // 12] for h in range(24)} for k, v in (("WS50M", (8, 8)), ("WD50M", (350, 10)))}))).encode())

    monkeypatch.setattr(era5.urllib.request, "urlopen", reply)
    a, b = datetime(2024, 3, 7, 12, tzinfo=UTC), datetime(2024, 3, 8, 12, tzinfo=UTC)
    got = era5.nasa([(48.1, 5.1, a), (48.0, 5.0, a), (48.1, 5.1, b), (48.1, 179.99, a)])
    assert len(urls) == 3 and "latitude=48.0&longitude=5.0&start=20240307" in urls[1] and got[2] is None and got[0] == got[1]
    assert (got[0][1] + 180) % 360 == pytest.approx(180, abs=0.1) and got[0][0] == pytest.approx(8, abs=0.2) and "longitude=-180.0" in "".join(urls)
