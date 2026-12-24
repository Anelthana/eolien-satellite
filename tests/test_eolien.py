"""Les conventions d'angle sont le premier risque du projet : on les verrouille ici."""
import numpy as np
import pytest
import torch

from eolien.angles import diff, err, err_axis, circ_mean, summary
from eolien.data import dihedral
from eolien.linz import tile_name
from eolien.model import AngleHead
from eolien.simulator import Turbine, render


def test_circulaire():
    assert err(359, 1) == pytest.approx(2)
    assert diff(1, 359) == pytest.approx(2)
    assert err_axis(5, 183) == pytest.approx(2)
    assert min(circ_mean([350, 10]), 360 - circ_mean([350, 10])) < 1e-6
    s = summary([0, 180], [0, 0])
    assert s["flip"] == 0.5 and s["axis_mae"] == pytest.approx(0)


def _centroid(yaw, **kw):
    """Barycentre (est, nord) des pixels clairs, relatif au centre, vue au nadir."""
    bg = np.full((200, 200, 3), 60, np.uint8)
    t = Turbine(yaw=yaw, radius=1.0, hub_h=80, nacelle=(14, 4, 4), sun=(0, 89.9), **kw)
    g = render(t, bg, 0.25)[..., 0]
    ys, xs = np.nonzero(g > 130)
    return (xs.mean() - 99.5) * 0.25, (99.5 - ys.mean()) * 0.25


@pytest.mark.parametrize("style", ["box", "taper", "egg"])
@pytest.mark.parametrize("yaw", [0, 45, 90, 200, 330])
def test_nacelle_derriere_le_rotor(yaw, style):
    e, n = _centroid(yaw, style=style)
    assert err(np.degrees(np.arctan2(e, n)), yaw + 180) < 8


def test_ombre_opposee_au_soleil():
    bg = np.full((400, 400, 3), 200, np.uint8)
    t = Turbine(yaw=0, hub_h=40, radius=5, sun=(90, 45))  # soleil à l'est : ombre à l'ouest
    img = render(t, bg, 0.5)[..., 1]
    ys, xs = np.nonzero(img < 150)
    assert xs.mean() < 200 - 20 and abs(ys.mean() - 200) < 6


@pytest.mark.parametrize("k", range(8))
def test_dihedral_suit_l_angle(k):
    """Un segment d'azimut connu doit garder un azimut cohérent après transformation."""
    yaw, n = 30.0, 101
    img = np.zeros((1, n, n, 3), np.uint8)
    for r in range(10, 45):
        a = np.deg2rad(yaw)
        img[0, int(round(50 - r * np.cos(a))), int(round(50 + r * np.sin(a)))] = 255
    out, y = dihedral(img, np.array([yaw]), k)
    ys, xs = np.nonzero(out[0, ..., 0])
    assert err(np.degrees(np.arctan2((xs - 50).mean(), (50 - ys).mean())), y[0]) < 2


@pytest.mark.parametrize("yaw", [0.0, 2.4, 91.0, 180.0, 357.7])
def test_decodage_sous_le_pas(yaw):
    h = AngleHead(8)
    z = 60 * torch.cos(torch.deg2rad(torch.tensor([yaw]))[:, None] - h.centers[None])
    assert err(h.decode(z)[0].item(), yaw) < 0.5


def test_nom_de_dalle():
    # Dalle vérifiée sur le catalogue LINZ : BH34_5000_1005, centre 175.489 E, 39.185 S.
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, 2193, always_xy=True).transform(175.4886, -39.1845)
    assert tile_name(x, y, 5000) == "BH34_5000_1005"


@pytest.mark.parametrize("k", range(8))
def test_tta_retour_au_repere(k):
    """Une distribution transformée puis ramenée doit pointer sur l'angle d'origine."""
    from eolien.infer import _bins_to_canonical
    h, yaw = AngleHead(8), np.array([37.0])
    _, yk = dihedral(np.zeros((1, 4, 4, 3), np.uint8), yaw, k)
    p = (60 * torch.cos(torch.deg2rad(torch.tensor(yk, dtype=torch.float32))[:, None] - h.centers[None])).softmax(1)
    assert err(h.decode(_bins_to_canonical(p, k).log())[0].item(), 37.0) < 0.5
