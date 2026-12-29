"""Vent ERA5 à 100 m : depuis le miroir public ARCO sur Google Cloud Storage, ou par le service web d'Open-Meteo."""
import json
import urllib.error
import urllib.request

import numpy as np

URL = "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"


def open_store():
    import zarr
    return zarr.open_group(URL, mode="r", storage_options={"token": "anon"})


def wind_100m(g, lat, lon, when):
    """(vitesse m/s, direction d'où vient le vent en degrés) à l'heure UTC ``when``."""
    t = int((np.datetime64(when, "h") - np.datetime64("1900-01-01T00", "h")).astype(int))
    i, j = int(round((90 - lat) / 0.25)), int(round((lon % 360) / 0.25)) % 1440
    u = float(g["100m_u_component_of_wind"][t, i, j])
    v = float(g["100m_v_component_of_wind"][t, i, j])
    return float(np.hypot(u, v)), float(np.degrees(np.arctan2(-u, -v)) % 360)


SERVICE, CELL, PACK = "archive-api.open-meteo.com", 0.25, 50  # service gratuit et sans clé ; maille (°) ; mailles par demande


def open_meteo(points):
    """Même vent, par un service web, sans rien installer. ``points`` : [(lat, lon, heure UTC)]. Renvoie [(vitesse, direction) ou None si ce jour n'est pas encore publié].

    N'envoie que la maille de 0,25° et le jour. Une panne du service lève ValueError, avec une phrase qui dit quoi faire."""
    cells = [(round(la / CELL) * CELL, (round(lo / CELL) * CELL + 180) % 360 - 180) for la, lo, _ in points]
    days: dict[str, set] = {}
    for c, (_, _, t) in zip(cells, points, strict=True):
        days.setdefault(f"{t:%Y-%m-%d}", set()).add(c)
    wind = {}
    for day, seen in days.items():
        todo = sorted(seen)
        for k in range(0, len(todo), PACK):
            for c, h in zip(todo[k:k + PACK], _ask(day, todo[k:k + PACK]), strict=True):
                wind[day, c] = None if None in h["wind_speed_100m"] or None in h["wind_direction_100m"] else (
                    np.array(h["wind_speed_100m"], float) * np.exp(1j * np.radians(np.array(h["wind_direction_100m"], float))))
    out: list[tuple[float, float] | None] = []
    for c, (_, _, t) in zip(cells, points, strict=True):
        if (w := wind[f"{t:%Y-%m-%d}", c]) is None:
            out.append(None)
            continue
        h = t.hour + t.minute / 60
        z = np.interp(h, np.arange(len(w)), w)
        out.append((float(abs(z)), float(np.degrees(np.angle(z)) % 360)))
    return out


def _ask(day, cells):
    url = (f"https://{SERVICE}/v1/archive?latitude={','.join(str(c[0]) for c in cells)}&longitude={','.join(str(c[1]) for c in cells)}"
           f"&start_date={day}&end_date={day}&hourly=wind_speed_100m,wind_direction_100m&wind_speed_unit=ms&models=era5")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien"}), timeout=60) as r:
            got = json.load(r)
        return [g["hourly"] for g in (got if isinstance(got, list) else [got])]
    except (OSError, ValueError, KeyError) as e:
        why = f"erreur {e.code}" if isinstance(e, urllib.error.HTTPError) else str(getattr(e, "reason", "") or type(e).__name__)
        raise ValueError(f"le vent du {day} n'a pas pu être pris sur {SERVICE} ({why}). Réessayez plus tard, ou donnez-le avec --wind-from et --wind-speed, ou lancez avec --offline") from e
