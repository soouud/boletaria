"""Paso final de train_shadow_model.py: entrena con todos los años, añade lo normal de cada comarca y escribe el fichero."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model import shadow as sh
from boletus_madrid.weather.aemet import blend_station_days

FIRST, LAST = date(2009, 9, 1), date(2025, 12, 31)
YEARS = range(2010, 2026)


def zone_history(zcfg, M) -> np.ndarray:
    """Lluvia, media y mínima diarias de la comarca con la misma mezcla de estaciones que usa la app."""
    row = {str(s): i for i, s in enumerate(M["id"])}
    j0, n = (FIRST - date(2009, 1, 1)).days, (LAST - FIRST).days + 1
    days = [(FIRST + timedelta(days=i)).isoformat() for i in range(n)]
    names = (("prec", "precip_mm"), ("tmed", "temp_2m_c"), ("tmin", "temp_min_c"))
    obs = {}
    for st in zcfg.stations:
        a = {out: M[k][row[st["idema"]], j0 : j0 + n] for k, out in names}
        obs[st["idema"]] = {d: {k: float(v[i]) for k, v in a.items() if np.isfinite(v[i])} for i, d in enumerate(days)}
    b = zcfg.bbox_wgs84
    mix = blend_station_days(obs, zcfg.stations, 0.5 * (b.min_lat + b.max_lat), 0.5 * (b.min_lon + b.max_lon), float(zcfg.ref_station["elev_m"]))
    out = np.array([[mix.get(d, {}).get(k, np.nan) for d in days] for _, k in names])
    gaps = np.isnan(out).sum(1)
    if gaps.max() > 40:
        raise SystemExit(f"{zcfg.zone_id}: demasiados huecos en el histórico {gaps}")
    for v in out:  # huecos sueltos: el día vecino
        bad = np.isnan(v)
        v[bad] = np.interp(np.flatnonzero(bad), np.flatnonzero(~bad), v[~bad])
    return out


def freeze(d, fit, fit_calendar, with_calendar, data_dir) -> None:
    if sh.MODEL_PATH.exists():
        raise SystemExit(f"{sh.MODEL_PATH.name} ya está congelado. Para otra versión, cambia MODEL_ID y MODEL_PATH.")
    use = d["free"] & ~d["centre"] & (d["tp"] != "A")
    cal = fit_calendar(d["doy"], d["cited"], d["sp"], use)
    m = fit(with_calendar(d["X"][use], cal, d["sp"][use], d["doy"][use]), d["cited"][use])
    zones = load_zones_config()
    M = np.load(data_dir.resolve().parent / "aemet" / "mat.npz") if not (data_dir / "aemet" / "mat.npz").exists() else np.load(data_dir / "aemet" / "mat.npz")
    M = {k: M[k] for k in M.files}
    days = [(FIRST + timedelta(days=i)).isoformat() for i in range((LAST - FIRST).days + 1)]
    doy, year = sh.day_of_year(days), np.array([int(x[:4]) for x in days])
    elev, norm, past = [], {}, []
    for zid, zcfg in zones.items():
        _, ras = load_raster_stack(DATA_DIR / "zones" / zid, fires=False)
        h = float(np.median(ras["dem"][ras["fcc_pct"] >= 30]))
        w = zone_history(zcfg, M)
        w[1:] += sh.LAPSE_C_PER_M * (h - float(zcfg.ref_station["elev_m"]))
        sig = sh.compute_signals(*w)
        nor = sh.normals(sig, doy)
        for k, v in nor.items():
            norm.setdefault(f"normal_{k}", []).append(v)
        idx = np.flatnonzero(year >= YEARS[0])
        per = np.full((4, len(YEARS), 53), np.nan)
        for s in range(4):
            v = sh.raw_score(m, sh.build_features(sig, nor, cal[s], idx, doy))
            for y in YEARS:
                for k in range(53):
                    q = (year[idx] == y) & ((doy[idx] - 1) // 7 == k)
                    if q.any():
                        per[s, y - YEARS[0], k] = v[q].mean()
        elev.append(h)
        past.append(per)
        print(f"  {zid:20s} altitud del bosque {h:.0f} m, lluvia media {w[0].mean() * 365:.0f} mm/año")
    m.update({k: np.array(v, np.float32) for k, v in norm.items()})
    m.update(calendar=cal, zones=np.array(list(zones)), zone_elev_m=np.array(elev), past_scores=np.array(past, np.float32),
             features=np.array(sh.FEATURES), species=np.array(sh.SPECIES), model_id=np.array(sh.MODEL_ID),
             stations=np.array([",".join(s["idema"] for s in z.stations) for z in zones.values()]))
    sh.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(sh.MODEL_PATH, **m)
    print(f"citas para aprender: {int((d['cited'] & use & (d['tp'] == 'Dp')).sum())}, de España: {int((d['cited'] & use & d['spain'] & (d['tp'] == 'Dp')).sum())}")
    print(f"{sh.MODEL_PATH}: {sh.MODEL_PATH.stat().st_size / 1e6:.2f} MB\nMODEL_SHA256 = \"{sh.file_sha256()}\"")
