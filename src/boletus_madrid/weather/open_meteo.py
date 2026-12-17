"""Open-Meteo ERA5-Land & Forecast client with local cache and Guadarrama reference scenarios."""

import calendar as _calendar
from dataclasses import dataclass
from datetime import date, timedelta
import json
import os
from pathlib import Path
import subprocess
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode
import numpy as np
import requests

from ..config import DATA_DIR


_AEMET_HIST_CACHE: Dict[str, Optional[Dict[str, Any]]] = {}


@dataclass
class DailyWeatherSeries:
    dates: List[str]
    precip_mm: np.ndarray          # daily precipitation sum (mm)
    temp_2m_c: np.ndarray          # daily mean 2m air temp (C)
    soil_temp_c: np.ndarray        # daily mean soil temp 0-7cm (C) at ref elevation
    soil_moisture: np.ndarray      # volumetric m3/m3 at ref elevation
    wind_kmh: np.ndarray           # daily max/mean 10m wind speed (km/h)
    et0_mm: np.ndarray             # FAO reference evapotranspiration (mm/day)
    ref_elevation_m: float = 1350.0
    source: str = "scenario"


def fetch_open_meteo_series(
    lat: float,
    lon: float,
    target_date: str,
    lookback_days: int = 28,
    forecast_days: int = 0,
    ref_elevation_m: float = 1350.0,
    cache_dir: Optional[Path] = None,
    timeout: float = 12.0,
) -> DailyWeatherSeries:
    """Fetch daily historical + forecast series spanning [target_date - lookback_days .. target_date + forecast_days]."""
    target = date.fromisoformat(target_date)
    start = target - timedelta(days=lookback_days)
    end = target + timedelta(days=forecast_days)
    today = date.today()

    cdir = cache_dir or (DATA_DIR / "weather_cache")
    cdir.mkdir(parents=True, exist_ok=True)
    cache_file = cdir / f"openmeteo_{lat:.3f}_{lon:.3f}_{start}_{end}.json"
    is_live_window = end > today - timedelta(days=5)
    live_cache_file = cdir / f"openmeteo_live_{lat:.3f}_{lon:.3f}_{today.isoformat()}.json"

    # Prefer today's unified live forecast snapshot when in the near-present/future window
    # so single-day and +10d forecast queries always read the exact same Open-Meteo run.
    req_end_cap = min(end, today + timedelta(days=15))
    if is_live_window and live_cache_file.exists():
        try:
            with open(live_cache_file, "r", encoding="utf-8") as f:
                live_payload = json.load(f)
            live_times = live_payload.get("daily", {}).get("time", [])
            if live_times and live_times[0] <= start.isoformat() and live_times[-1] >= req_end_cap.isoformat():
                return _parse_open_meteo_payload(
                    live_payload,
                    ref_elevation_m,
                    source="open-meteo-cache",
                    start_iso=start.isoformat(),
                    end_iso=end.isoformat(),
                )
        except (json.JSONDecodeError, KeyError, ValueError):
            try:
                live_cache_file.unlink()
            except OSError:
                pass

    payload = None
    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                payload = json.load(f)
            c_times = payload.get("daily", {}).get("time", [])
            if c_times and c_times[0] <= start.isoformat() and c_times[-1] >= req_end_cap.isoformat():
                return _parse_open_meteo_payload(
                    payload,
                    ref_elevation_m,
                    source="open-meteo-cache",
                    start_iso=start.isoformat(),
                    end_iso=end.isoformat(),
                )
        except (json.JSONDecodeError, KeyError, ValueError):
            try:
                cache_file.unlink()
            except OSError:
                pass

    # Use archive endpoint for past dates, forecast endpoint for near-present/future
    if not is_live_window:
        url = "https://archive-api.open-meteo.com/v1/archive"
        params = {
            "latitude": lat,
            "longitude": lon,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "daily": ",".join([
                "temperature_2m_mean",
                "precipitation_sum",
                "et0_fao_evapotranspiration",
                "wind_speed_10m_max",
            ]),
            "hourly": "soil_temperature_0_to_7cm,soil_moisture_0_to_7cm",
            "timezone": "Europe/Madrid",
        }
    else:
        url = "https://api.open-meteo.com/v1/forecast"
        past_days = min(max((today - start).days, lookback_days, 28), 92)
        days_ahead = max(0, (end - today).days)
        fc_days = min(max(days_ahead + 2, forecast_days + 2, 16), 16)
        params = {
            "latitude": lat,
            "longitude": lon,
            "past_days": past_days,
            "forecast_days": fc_days,
            "daily": ",".join([
                "temperature_2m_mean",
                "precipitation_sum",
                "et0_fao_evapotranspiration",
                "wind_speed_10m_max",
            ]),
            "hourly": "soil_temperature_6cm,soil_moisture_1_to_3cm",
            "timezone": "Europe/Madrid",
        }

    try:
        resp = requests.get(url, params=params, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
    except requests.exceptions.SSLError:
        # Fallback to native macOS /usr/bin/curl using System Keychain TLS trust
        full_url = f"{url}?{urlencode(params)}"
        res = subprocess.run(
            ["/usr/bin/curl", "-fsSL", "--max-time", str(int(max(timeout, 15))), full_url],
            check=True,
            stdout=subprocess.PIPE,
        )
        payload = json.loads(res.stdout.decode("utf-8"))

    tmp_file = cache_file.with_suffix(f".tmp.{os.getpid()}")
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    os.replace(tmp_file, cache_file)

    if is_live_window and start >= today - timedelta(days=35) and end <= today + timedelta(days=15):
        tmp_live = live_cache_file.with_suffix(f".tmp.{os.getpid()}")
        with open(tmp_live, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        os.replace(tmp_live, live_cache_file)

    return _parse_open_meteo_payload(
        payload,
        ref_elevation_m,
        source="open-meteo-live",
        start_iso=start.isoformat(),
        end_iso=end.isoformat(),
    )


def _parse_open_meteo_payload(
    payload: Dict,
    ref_elevation_m: float,
    source: str,
    start_iso: Optional[str] = None,
    end_iso: Optional[str] = None,
) -> DailyWeatherSeries:
    daily = payload["daily"]
    dates = list(daily["time"])
    n = len(dates)

    precip = np.array([v if v is not None else 0.0 for v in daily["precipitation_sum"]], dtype=np.float64)
    temp_2m = np.array([v if v is not None else 12.0 for v in daily["temperature_2m_mean"]], dtype=np.float64)
    wind = np.array([v if v is not None else 10.0 for v in daily["wind_speed_10m_max"]], dtype=np.float64)
    et0 = np.array([v if v is not None else 2.0 for v in daily["et0_fao_evapotranspiration"]], dtype=np.float64)

    hourly = payload.get("hourly", {})
    st_key = "soil_temperature_0_to_7cm" if "soil_temperature_0_to_7cm" in hourly else "soil_temperature_6cm"
    sm_key = "soil_moisture_0_to_7cm" if "soil_moisture_0_to_7cm" in hourly else "soil_moisture_1_to_3cm"

    if st_key in hourly and sm_key in hourly and len(hourly[st_key]) >= n * 24:
        st_h = np.array([v if v is not None else np.nan for v in hourly[st_key][: n * 24]], dtype=np.float64)
        sm_h = np.array([v if v is not None else np.nan for v in hourly[sm_key][: n * 24]], dtype=np.float64)
        soil_temp = np.nanmean(st_h.reshape(n, 24), axis=1)
        soil_moist = np.nanmean(sm_h.reshape(n, 24), axis=1)
        soil_temp = np.where(np.isnan(soil_temp), temp_2m + 0.5, soil_temp)
        soil_moist = np.where(np.isnan(soil_moist), 0.25, soil_moist)
    else:
        soil_temp = temp_2m + 0.5
        soil_moist = np.full(n, 0.25, dtype=np.float64)

    if start_iso or end_iso:
        keep = [
            i
            for i, d_str in enumerate(dates)
            if (start_iso is None or d_str >= start_iso) and (end_iso is None or d_str <= end_iso)
        ]
        if keep:
            idx = np.asarray(keep, dtype=np.int64)
            dates = [dates[i] for i in keep]
            precip = precip[idx]
            temp_2m = temp_2m[idx]
            soil_temp = soil_temp[idx]
            soil_moist = soil_moist[idx]
            wind = wind[idx]
            et0 = et0[idx]

    elev = float(payload.get("elevation", ref_elevation_m))
    return DailyWeatherSeries(
        dates=dates,
        precip_mm=precip,
        temp_2m_c=temp_2m,
        soil_temp_c=soil_temp,
        soil_moisture=soil_moist,
        wind_kmh=wind,
        et0_mm=et0,
        ref_elevation_m=elev,
        source=source,
    )


def build_scenario_series(
    scenario: str = "autumn_bloom",
    target_date: str = "2026-10-18",
    forecast_days: int = 0,
) -> DailyWeatherSeries:
    """Generate realistic Guadarrama meteorological episodes (29d lookback + optional forward forecast days).

    Scenarios:
      - autumn_bloom: Heavy rain pulse 11-18d before target_date + mild sunny days (peak Boletus)
      - early_warm_storm: Late-August / Sept convective storm favoring B. aereus & B. reticulatus
      - dry_windy: Dry spell with strong desiccating north wind (with frontal rain arriving mid-forecast)
      - late_frost: November cold snap freezing high north slopes while low south slopes remain warm
    """
    base_n = 29
    extra_n = max(int(forecast_days), 0)
    total_n = base_n + extra_n
    base_end = date.fromisoformat(target_date)
    start_d = base_end - timedelta(days=base_n - 1)
    dates = [(start_d + timedelta(days=i)).isoformat() for i in range(total_n)]

    precip = np.zeros(total_n)
    if scenario == "autumn_bloom":
        # Heavy rain pulse 11-18 days ago + light follow-up showers keeping litter damp
        precip[10:18] = [8.0, 16.0, 24.0, 18.0, 10.0, 5.0, 7.0, 3.0]
        precip[22:26] = [4.0, 6.0, 3.0, 1.5]
        if extra_n > 0:
            # Gentle autumn front on +2/+3 followed by cool clear drying on +7..+10
            fc_rain = [0.0, 3.5, 11.0, 4.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
            n_fill = min(extra_n, len(fc_rain))
            precip[base_n : base_n + n_fill] = fc_rain[:n_fill]
        # Keep historical [0..base_n-1] invariant to forecast_days (prefix-consistent)
        hist_t = np.linspace(16.5, 13.5, base_n)
        if extra_n > 0:
            fc_t = 13.5 - 0.18 * np.arange(1, extra_n + 1, dtype=np.float64)
            base_t = np.concatenate([hist_t, fc_t])
        else:
            base_t = hist_t
        temp_2m = base_t + np.sin(np.arange(total_n) * 0.4) * 1.0
        soil_temp = temp_2m + 1.1
        soil_moist = np.clip(0.20 + np.convolve(precip, np.exp(-np.arange(18) * 0.08), mode="full")[:total_n] * 0.0042, 0.17, 0.40)
        wind = np.full(total_n, 10.0)
        wind[18:base_n] = 8.0
        if extra_n > 0:
            wind[base_n:] = np.minimum(18.0, 8.0 + (8.0 / 9.0) * np.arange(extra_n, dtype=np.float64))
        et0 = np.full(total_n, 1.6)
    elif scenario == "early_warm_storm":
        precip[12:16] = [16.0, 28.0, 11.0, 4.0]
        if extra_n > 0:
            fc_rain = [6.0, 14.0, 3.0, 0.0, 0.0, 2.0, 0.0, 0.0, 0.0, 0.0]
            n_fill = min(extra_n, len(fc_rain))
            precip[base_n : base_n + n_fill] = fc_rain[:n_fill]
        hist_t = np.linspace(22.0, 16.0, base_n)
        if extra_n > 0:
            fc_t = np.maximum(13.0, 16.0 - 0.22 * np.arange(1, extra_n + 1, dtype=np.float64))
            temp_2m = np.concatenate([hist_t, fc_t])
        else:
            temp_2m = hist_t
        soil_temp = temp_2m + 1.2
        soil_moist = np.clip(0.13 + np.convolve(precip, np.exp(-np.arange(15) * 0.15), mode="full")[:total_n] * 0.0042, 0.11, 0.36)
        wind = np.full(total_n, 10.0)
        hist_et0 = np.linspace(3.4, 2.2, base_n)
        if extra_n > 0:
            fc_et0 = np.maximum(1.6, 2.2 - 0.05 * np.arange(1, extra_n + 1, dtype=np.float64))
            et0 = np.concatenate([hist_et0, fc_et0])
        else:
            et0 = hist_et0
    elif scenario == "dry_windy":
        precip[2] = 5.0
        if extra_n > 0:
            # Atlantic front arrives days +2..+4, starting soil recharge
            fc_rain = [0.0, 4.0, 18.0, 14.0, 6.0, 0.0, 0.0, 2.0, 0.0, 0.0]
            n_fill = min(extra_n, len(fc_rain))
            precip[base_n : base_n + n_fill] = fc_rain[:n_fill]
        hist_t = np.linspace(15.5, 13.5, base_n)
        if extra_n > 0:
            fc_t = np.maximum(11.5, 13.5 - 0.12 * np.arange(1, extra_n + 1, dtype=np.float64))
            temp_2m = np.concatenate([hist_t, fc_t])
        else:
            temp_2m = hist_t
        soil_temp = temp_2m - 0.5
        soil_moist = np.clip(0.12 + np.convolve(precip, np.exp(-np.arange(16) * 0.10), mode="full")[:total_n] * 0.0045, 0.10, 0.34)
        wind = np.full(total_n, 29.0)
        if extra_n > 0:
            wind[base_n:] = np.maximum(8.0, 24.0 - (14.0 / 9.0) * np.arange(extra_n, dtype=np.float64))
        hist_et0 = np.linspace(3.8, 2.0, base_n)
        if extra_n > 0:
            fc_et0 = np.maximum(1.4, 2.0 - 0.06 * np.arange(1, extra_n + 1, dtype=np.float64))
            et0 = np.concatenate([hist_et0, fc_et0])
        else:
            et0 = hist_et0
    elif scenario == "late_frost":
        precip[10:15] = [12.0, 19.0, 14.0, 8.0, 5.0]
        if extra_n > 0:
            fc_rain = [2.0, 0.0, 0.0, 0.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0]
            n_fill = min(extra_n, len(fc_rain))
            precip[base_n : base_n + n_fill] = fc_rain[:n_fill]
        hist_t = np.concatenate([np.linspace(13.0, 9.5, 20), np.linspace(8.5, 3.2, 9)])
        if extra_n > 0:
            fc_t = np.maximum(0.5, 3.0 - (1.8 / 9.0) * np.arange(extra_n, dtype=np.float64))
            temp_2m = np.concatenate([hist_t, fc_t])
        else:
            temp_2m = hist_t
        soil_temp = temp_2m + 1.1
        soil_moist = np.clip(0.24 + np.convolve(precip, np.exp(-np.arange(15) * 0.10), mode="full")[:total_n] * 0.004, 0.20, 0.43)
        wind = np.full(total_n, 13.0)
        et0 = np.full(total_n, 1.1)
    else:
        raise ValueError(f"Unknown scenario: {scenario}")

    return DailyWeatherSeries(
        dates=dates,
        precip_mm=precip,
        temp_2m_c=temp_2m,
        soil_temp_c=soil_temp,
        soil_moisture=soil_moist,
        wind_kmh=wind,
        et0_mm=et0,
        ref_elevation_m=1350.0,
        source=f"scenario:{scenario}",
    )


_GUADARRAMA_MONTHLY_NORMALS = {
    # month: (temp_2m_c @1350m, monthly_precip_mm, wind_kmh, et0_mm_day)
    1: (2.2, 54.0, 14.5, 0.9),
    2: (3.1, 48.0, 14.0, 1.2),
    3: (5.8, 52.0, 13.5, 1.9),
    4: (7.9, 64.0, 12.8, 2.5),
    5: (11.8, 60.0, 11.5, 3.4),
    6: (16.9, 32.0, 11.0, 4.4),
    7: (20.4, 14.0, 11.2, 5.0),
    8: (19.9, 17.0, 10.8, 4.5),
    9: (15.4, 38.0, 11.0, 3.1),
    10: (10.6, 86.0, 12.0, 1.9),
    11: (5.4, 76.0, 13.5, 1.1),
    12: (2.9, 60.0, 14.2, 0.9),
}


def build_monthly_climatology_series(
    month: int,
    target_date: Optional[str] = None,
    station_idema: Optional[str] = None,
    ref_elevation_m: float = 1350.0,
    forecast_days: int = 0,
) -> DailyWeatherSeries:
    """Infer daily 29d(+forecast) weather series for an estimated month from AEMET 2010-2026 history."""
    m = max(1, min(int(month), 12))
    base_end = date.fromisoformat(target_date[:10]) if target_date else date(2026, m, 15)
    base_n = 29
    extra_n = max(int(forecast_days), 0)
    total_n = base_n + extra_n
    # Compute over a fixed horizon (>= base_n + 14) so smoothing & prefix values are invariant to forecast_days
    full_n = max(total_n, base_n + 14)
    start_d = base_end - timedelta(days=base_n - 1)
    dates = [(start_d + timedelta(days=i)).isoformat() for i in range(total_n)]

    st_id = str(station_idema or "3104Y")
    hist_path = DATA_DIR / "weather_cache" / "aemet_historical" / f"aemet_hist_{st_id}_2010_2026.json"
    used_aemet = False

    temp_vals = np.zeros(full_n, dtype=np.float64)
    precip_vals = np.zeros(full_n, dtype=np.float64)
    wind_vals = np.zeros(full_n, dtype=np.float64)
    norm_t, norm_p_mo, norm_w, base_et0 = _GUADARRAMA_MONTHLY_NORMALS[m]
    elev_used = float(ref_elevation_m)

    raw_hist = _AEMET_HIST_CACHE.get(st_id)
    if st_id not in _AEMET_HIST_CACHE:
        raw_hist = None
        if hist_path.exists():
            try:
                loaded = json.loads(hist_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and loaded:
                    raw_hist = loaded
            except Exception:
                raw_hist = None
        _AEMET_HIST_CACHE[st_id] = raw_hist

    if raw_hist:
        try:
            raw = raw_hist
            if isinstance(raw, dict) and raw:
                t_buckets: List[List[float]] = [[] for _ in range(full_n)]
                p_buckets: List[List[float]] = [[] for _ in range(full_n)]
                w_buckets: List[List[float]] = [[] for _ in range(full_n)]
                all_m_t: List[float] = []
                all_m_p: List[float] = []
                all_m_w: List[float] = []

                for d_iso, rec in raw.items():
                    if len(d_iso) >= 7 and int(d_iso[5:7]) == m:
                        if rec.get("temp_2m_c") is not None:
                            all_m_t.append(float(rec["temp_2m_c"]))
                        if rec.get("precip_mm") is not None:
                            all_m_p.append(float(rec["precip_mm"]))
                        if rec.get("wind_kmh") is not None:
                            all_m_w.append(float(rec["wind_kmh"]))

                if all_m_t and all_m_p:
                    mean_t = float(np.mean(all_m_t))
                    mean_p = float(np.mean(all_m_p))
                    mean_w = float(np.mean(all_m_w)) if all_m_w else norm_w

                    for yr in range(2010, 2027):
                        anchor = date(yr, m, min(base_end.day, _calendar.monthrange(yr, m)[1]))
                        for idx_k in range(full_n):
                            off = idx_k - (base_n - 1)
                            d_k = (anchor + timedelta(days=off)).isoformat()
                            rec = raw.get(d_k)
                            if not rec:
                                continue
                            if rec.get("temp_2m_c") is not None:
                                t_buckets[idx_k].append(float(rec["temp_2m_c"]))
                            if rec.get("precip_mm") is not None:
                                p_buckets[idx_k].append(float(rec["precip_mm"]))
                            if rec.get("wind_kmh") is not None:
                                w_buckets[idx_k].append(float(rec["wind_kmh"]))

                    for idx_k in range(full_n):
                        temp_vals[idx_k] = float(np.mean(t_buckets[idx_k])) if t_buckets[idx_k] else mean_t
                        precip_vals[idx_k] = float(np.mean(p_buckets[idx_k])) if p_buckets[idx_k] else mean_p
                        wind_vals[idx_k] = float(np.mean(w_buckets[idx_k])) if w_buckets[idx_k] else mean_w

                    kernel = np.array([0.15, 0.22, 0.26, 0.22, 0.15], dtype=np.float64)
                    raw_p_sum = float(np.sum(precip_vals))
                    temp_vals = np.convolve(np.pad(temp_vals, 2, mode="edge"), kernel, mode="valid")
                    precip_vals = np.convolve(np.pad(precip_vals, 2, mode="edge"), kernel, mode="valid")
                    if float(np.sum(precip_vals)) > 0:
                        precip_vals *= raw_p_sum / float(np.sum(precip_vals))
                    wind_vals = np.convolve(np.pad(wind_vals, 2, mode="edge"), kernel, mode="valid")
                    used_aemet = True
        except Exception:
            used_aemet = False

    if not used_aemet:
        lapse_adj = -0.006 * (elev_used - 1350.0)
        seasonal_slope = {12: -0.05, 1: -0.02, 2: 0.05, 3: 0.09, 4: 0.10, 5: 0.14,
                          6: 0.12, 7: 0.04, 8: -0.06, 9: -0.14, 10: -0.16, 11: -0.12}[m]
        offsets = (np.arange(full_n) - (base_n - 1)) + (base_end.day - 15)
        temp_vals = norm_t + lapse_adj + seasonal_slope * offsets
        daily_p = norm_p_mo / 30.0
        precip_vals = np.full(full_n, daily_p, dtype=np.float64)
        wind_vals = np.full(full_n, norm_w, dtype=np.float64)

    soil_temp = np.empty(full_n, dtype=np.float64)
    st_cur = float(temp_vals[0]) + (0.9 if m in (10, 11, 12, 1, 2) else 0.3)
    for i in range(full_n):
        st_cur = 0.72 * st_cur + 0.28 * (float(temp_vals[i]) + (0.9 if m in (10, 11, 12, 1, 2) else 0.3))
        soil_temp[i] = st_cur

    et0 = np.clip(base_et0 + 0.05 * (temp_vals - norm_t), 0.6, 6.2)
    rain_decay = np.convolve(precip_vals, np.exp(-np.arange(16) * 0.11), mode="full")[:full_n]
    soil_moist = np.clip(0.16 + rain_decay * 0.0046 - 0.016 * (et0 - 1.5), 0.09, 0.41)

    source = f"aemet-climatologia-{st_id}-m{m:02d}" if used_aemet else f"climatologia-guadarrama-m{m:02d}"
    return DailyWeatherSeries(
        dates=dates,
        precip_mm=precip_vals[:total_n],
        temp_2m_c=temp_vals[:total_n],
        soil_temp_c=soil_temp[:total_n],
        soil_moisture=soil_moist[:total_n],
        wind_kmh=wind_vals[:total_n],
        et0_mm=et0[:total_n],
        ref_elevation_m=elev_used,
        source=source,
    )
