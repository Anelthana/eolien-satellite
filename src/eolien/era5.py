"""Vent ERA5 (100 m) depuis le miroir public ARCO sur Google Cloud Storage."""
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
