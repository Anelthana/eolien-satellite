"""Vent ERA5 à 100 m : depuis le miroir public ARCO sur Google Cloud Storage, ou par le service web d'Open-Meteo. Et un second avis, MERRA-2, par la NASA."""
import json
import time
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


SERVICE, CELL, PACK, MINUTE = "archive-api.open-meteo.com", 0.25, 50, 500  # service gratuit et sans clé, hors usage commercial ; maille (°) ; mailles par demande ; par minute (600 permises)


RETRY = 5, 60  # secondes d'attente avant un deuxième, puis un troisième essai


def open_meteo(points):
    """Même vent, par un service web, sans rien installer. ``points`` : [(lat, lon, heure UTC)]. Renvoie [(vitesse, direction) ou None si ce jour n'est pas encore publié].

    N'envoie que la maille de 0,25° et le jour. Une panne du service lève ValueError, avec une phrase qui dit quoi faire."""
    cells = [(round(la / CELL) * CELL, (round(lo / CELL) * CELL + 180) % 360 - 180) for la, lo, _ in points]
    days: dict[str, set] = {}
    for c, (_, _, t) in zip(cells, points, strict=True):
        days.setdefault(f"{t:%Y-%m-%d}", set()).add(c)
    wind, sent = {}, 0
    for day, seen in days.items():
        todo = sorted(seen)
        for k in range(0, len(todo), PACK):
            if sent + len(todo[k:k + PACK]) > MINUTE:
                time.sleep(60)
                sent = 0
            sent += len(todo[k:k + PACK])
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
    return _get(url, SERVICE, day, lambda got: [g["hourly"] for g in (got if isinstance(got, list) else [got])])


def _get(url, service, day, pick):
    for pause in (*RETRY, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien"}), timeout=30) as r:
                return pick(json.load(r))
        except (OSError, ValueError, KeyError) as e:
            code = e.code if isinstance(e, urllib.error.HTTPError) else None
            if pause is None or code not in (None, 429) and code < 500:  # une demande refusée le sera encore
                why = f"erreur {code}" if code else str(getattr(e, "reason", "") or "pas de réponse")
                raise ValueError(f"le vent du {day} n'a pas pu être pris sur {service} ({why}). Réessayez plus tard, ou donnez-le avec --wind-from et --wind-speed, ou lancez avec --offline") from e
            time.sleep(pause)
    raise AssertionError  # jamais atteint


NASA = "power.larc.nasa.gov"  # service gratuit et sans clé : MERRA-2 à 50 m, un autre modèle qu'ERA5


def nasa(points):
    """Second avis sur le vent, à 50 m. Mêmes entrées et sorties que ``open_meteo`` ; n'envoie que la maille (0,5 sur 0,625°) et le jour."""
    cells = [(round(la / 0.5) * 0.5, (round(lo / 0.625) * 0.625 + 180) % 360 - 180, f"{t:%Y%m%d}") for la, lo, t in points]
    wind = {}
    for la, lo, day in sorted(set(cells)):
        url = (f"https://{NASA}/api/temporal/hourly/point?parameters=WS50M,WD50M&community=RE&latitude={la}&longitude={lo}"
               f"&start={day}&end={day}&format=JSON&time-standard=UTC")
        wind[la, lo, day] = _get(url, NASA, day, lambda got: [np.array([v for _, v in sorted(got["properties"]["parameter"][k].items())], float) for k in ("WS50M", "WD50M")])
    out: list[tuple[float, float] | None] = []
    for c, (_, _, t) in zip(cells, points, strict=True):
        v, d = wind[c]
        if len(v) != 24 or min(v.min(), d.min()) < 0:  # jour pas encore publié : -999
            out.append(None)
            continue
        z = np.interp(t.hour + t.minute / 60, np.arange(24) + 0.5, v * np.exp(1j * np.radians(d)))  # moyennes de l'heure
        out.append((float(abs(z)), float(np.degrees(np.angle(z)) % 360)))
    return out
