"""AEMET OpenData REST client and Open-Meteo fusion helpers (requires AEMET_API_KEY)."""

import base64
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any, Dict, List, Optional
import numpy as np
import requests

from ..config import DATA_DIR, load_dotenv_if_present
from .open_meteo import DailyWeatherSeries


def get_aemet_key_expiry(api_key: Optional[str] = None) -> Dict[str, Any]:
    """Inspect AEMET JWT expiration locally (no network call) to track the 3-month validity window."""
    load_dotenv_if_present()
    token = (api_key or os.environ.get("AEMET_API_KEY") or "").strip()
    if not token:
        return {
            "configured": False,
            "expires_on": None,
            "days_remaining": None,
            "is_expired": False,
            "expiring_soon": False,
        }
    parts = token.split(".")
    if len(parts) < 2:
        return {
            "configured": True,
            "expires_on": None,
            "days_remaining": None,
            "is_expired": False,
            "expiring_soon": False,
        }
    try:
        payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
        exp_ts = payload.get("exp")
        if exp_ts is None:
            return {
                "configured": True,
                "expires_on": None,
                "days_remaining": None,
                "is_expired": False,
                "expiring_soon": False,
            }
        exp_dt = datetime.fromtimestamp(float(exp_ts), tz=timezone.utc).date()
        days_rem = (exp_dt - date.today()).days
        return {
            "configured": True,
            "expires_on": exp_dt.isoformat(),
            "days_remaining": int(days_rem),
            "is_expired": days_rem < 0,
            "expiring_soon": 0 <= days_rem <= 14,
        }
    except Exception:
        return {
            "configured": True,
            "expires_on": None,
            "days_remaining": None,
            "is_expired": False,
            "expiring_soon": False,
        }


def _decode_json_bytes(raw: bytes) -> Any:
    """Decode AEMET JSON payloads handling both UTF-8 and ISO-8859-15 / Latin-1 responses."""
    try:
        return json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return json.loads(raw.decode("latin-1"))


def parse_aemet_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    """Parse AEMET Spanish-formatted numbers ('12,4' -> 12.4, 'Ip' -> 0.05)."""
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s:
        return default
    if s.lower() == "ip":
        return 0.05
    if s.lower() in ("acum", "varias", "nan", "-"):
        return default
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return default


class AEMETClient:
    """Thin client handling AEMET OpenData's two-step HATEOAS JSON responses."""

    BASE_URL = "https://opendata.aemet.es/opendata/api"

    def __init__(self, api_key: Optional[str] = None, timeout: float = 15.0):
        load_dotenv_if_present()
        self.api_key = (api_key or os.environ.get("AEMET_API_KEY") or "").strip() or None
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        if not bool(self.api_key and self.api_key.strip()):
            return False
        exp_info = get_aemet_key_expiry(self.api_key)
        return not exp_info.get("is_expired", False)

    def _http_get_bytes(self, url: str, headers: Optional[Dict[str, str]] = None) -> bytes:
        last_exc: Optional[Exception] = None
        for attempt in range(3):
            try:
                resp = requests.get(url, headers=headers or {}, timeout=self.timeout)
                if resp.status_code == 429 and attempt < 2:
                    time.sleep(2.5 * (attempt + 1))
                    continue
                resp.raise_for_status()
                return resp.content
            except requests.exceptions.SSLError:
                cmd = ["/usr/bin/curl", "-fsSL", "--max-time", str(int(max(self.timeout, 15)))]
                for k, v in (headers or {}).items():
                    cmd.extend(["-H", f"{k}: {v}"])
                cmd.append(url)
                res = subprocess.run(cmd, check=True, stdout=subprocess.PIPE)
                return res.stdout
            except requests.exceptions.RequestException as exc:
                last_exc = exc
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise
        raise last_exc or RuntimeError(f"Failed to fetch AEMET URL: {url}")

    def _get_json(self, path: str) -> Any:
        if not self.is_configured:
            raise RuntimeError("AEMET_API_KEY is not configured or has expired.")
        url = f"{self.BASE_URL}{path}"
        meta_raw = self._http_get_bytes(url, headers={"api_key": self.api_key, "Accept": "application/json"})
        meta = _decode_json_bytes(meta_raw)
        if not isinstance(meta, dict) or "datos" not in meta:
            raise RuntimeError(f"Unexpected AEMET metadata response: {meta}")
        data_raw = self._http_get_bytes(meta["datos"])
        return _decode_json_bytes(data_raw)

    def get_station_daily(self, idema: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """Fetch daily climatological records (dates as YYYY-MM-DD)."""
        s_str = f"{start_date}T00:00:00UTC"
        e_str = f"{end_date}T23:59:59UTC"
        path = f"/valores/climatologicos/diarios/datos/fechaini/{s_str}/fechafin/{e_str}/estacion/{idema}"
        return self._get_json(path)

    def get_current_observations(self, idema: str) -> List[Dict[str, Any]]:
        """Fetch latest conventional hourly station observations (last 24h)."""
        return self._get_json(f"/observacion/convencional/datos/estacion/{idema}")

    def get_municipality_forecast(self, ine_code: str) -> List[Dict[str, Any]]:
        """Fetch 7-day daily official forecast for a Spanish municipality (5-digit INE code)."""
        return self._get_json(f"/prediccion/especifica/municipio/diaria/{ine_code}")


def fetch_aemet_daily_summary(
    idema: str,
    target_date: str,
    lookback_days: int = 28,
    api_key: Optional[str] = None,
    cache_dir: Optional[Path] = None,
) -> Dict[str, Dict[str, float]]:
    """Fetch and normalize daily AEMET records (climatology + last-24h conventional) keyed by YYYY-MM-DD."""
    client = AEMETClient(api_key=api_key)
    if not client.is_configured:
        return {}

    target = date.fromisoformat(target_date)
    start = target - timedelta(days=lookback_days)
    cdir = cache_dir or (DATA_DIR / "weather_cache")
    cdir.mkdir(parents=True, exist_ok=True)
    cache_file = cdir / f"aemet_{idema}_{start}_{target}.json"

    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            try:
                cache_file.unlink()
            except OSError:
                pass

    # Reuse any wider same-target AEMET cache file (e.g. 35d daily sync covering a 28d request)
    for cand in sorted(cdir.glob(f"aemet_{idema}_*_{target}.json")):
        try:
            parts = cand.stem.split("_")
            cand_start = parts[-2]
            if cand_start <= start.isoformat():
                with open(cand, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data:
                    return {k: v for k, v in data.items() if k >= start.isoformat()}
        except (OSError, json.JSONDecodeError, ValueError, IndexError):
            continue

    records_by_date: Dict[str, Dict[str, float]] = {}

    # 1. Validated daily climatology (typically has ~4-day publication lag)
    try:
        daily_raw = client.get_station_daily(idema, start.isoformat(), target.isoformat())
        for rec in daily_raw:
            d_str = rec.get("fecha")
            if not d_str:
                continue
            prec = parse_aemet_float(rec.get("prec"))
            tmed = parse_aemet_float(rec.get("tmed"))
            tmin = parse_aemet_float(rec.get("tmin"))
            vel_ms = parse_aemet_float(rec.get("velmedia"))
            entry: Dict[str, float] = {}
            if prec is not None:
                entry["precip_mm"] = prec
            if tmed is not None:
                entry["temp_2m_c"] = tmed
            if tmin is not None:
                entry["temp_min_c"] = tmin
            if vel_ms is not None:
                entry["wind_kmh"] = vel_ms * 3.6
            if entry:
                records_by_date[d_str] = entry
    except Exception:
        pass

    # 2. Near-real-time conventional observations (last 24h) if target is recent
    if abs((date.today() - target).days) <= 2:
        try:
            obs_raw = client.get_current_observations(idema)
            grouped = defaultdict(list)
            for rec in obs_raw:
                fint = rec.get("fint", "")
                if len(fint) >= 10:
                    grouped[fint[:10]].append(rec)
            for d_str, rows in grouped.items():
                precs = [parse_aemet_float(r.get("prec"), 0.0) for r in rows]
                tas = [parse_aemet_float(r.get("ta")) for r in rows if parse_aemet_float(r.get("ta")) is not None]
                tmins = [
                    parse_aemet_float(r.get("tamin"))
                    if parse_aemet_float(r.get("tamin")) is not None
                    else parse_aemet_float(r.get("ta"))
                    for r in rows
                ]
                tmins_clean = [t for t in tmins if t is not None]
                vvs = [parse_aemet_float(r.get("vv")) for r in rows if parse_aemet_float(r.get("vv")) is not None]
                entry = {}
                if precs:
                    entry["precip_mm"] = float(sum(p for p in precs if p is not None))
                if tas:
                    entry["temp_2m_c"] = float(np.mean(tas))
                if tmins_clean:
                    entry["temp_min_c"] = float(min(tmins_clean))
                if vvs:
                    entry["wind_kmh"] = float(np.mean(vvs)) * 3.6
                if entry:
                    records_by_date[d_str] = entry
        except Exception:
            pass

    if records_by_date:
        tmp_file = cache_file.with_suffix(f".tmp.{os.getpid()}")
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(records_by_date, f)
        os.replace(tmp_file, cache_file)

    return records_by_date


def fetch_aemet_forecast_7d(
    ine_code: str,
    api_key: Optional[str] = None,
    cache_dir: Optional[Path] = None,
) -> Dict[str, Dict[str, float]]:
    """Fetch 7-day AEMET municipal forecast (mean temp, wind, precip probability-weighted estimate)."""
    client = AEMETClient(api_key=api_key)
    if not client.is_configured or not ine_code:
        return {}

    cdir = cache_dir or (DATA_DIR / "weather_cache")
    cdir.mkdir(parents=True, exist_ok=True)
    cache_file = cdir / f"aemet_fc_{ine_code}_{date.today().isoformat()}.json"

    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            try:
                cache_file.unlink()
            except OSError:
                pass

    out: Dict[str, Dict[str, float]] = {}
    try:
        raw = client.get_municipality_forecast(ine_code)
        days = raw[0].get("prediccion", {}).get("dia", []) if raw else []
        for d in days:
            d_str = str(d.get("fecha", ""))[:10]
            if len(d_str) != 10:
                continue
            entry: Dict[str, float] = {}
            temp = d.get("temperatura", {})
            tmax = parse_aemet_float(temp.get("maxima"))
            tmin = parse_aemet_float(temp.get("minima"))
            if tmax is not None and tmin is not None:
                entry["temp_2m_c"] = 0.5 * (tmax + tmin)
            if tmin is not None:
                entry["temp_min_c"] = tmin
            # Extract max wind speed across day periods
            winds = [parse_aemet_float(v.get("velocidad")) for v in d.get("viento", []) if isinstance(v, dict)]
            winds_clean = [w for w in winds if w is not None]
            if winds_clean:
                entry["wind_kmh"] = float(np.mean(winds_clean))
            # Extract precipitation probability (%)
            probs = [parse_aemet_float(p.get("value")) for p in d.get("probPrecipitacion", []) if isinstance(p, dict)]
            probs_clean = [p for p in probs if p is not None]
            if probs_clean:
                entry["precip_prob_pct"] = float(max(probs_clean))
            if entry:
                out[d_str] = entry
    except Exception:
        return {}

    if out:
        tmp_file = cache_file.with_suffix(f".tmp.{os.getpid()}")
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(out, f)
        os.replace(tmp_file, cache_file)
    return out


def fuse_aemet_with_open_meteo(
    base_series: DailyWeatherSeries,
    aemet_by_date: Dict[str, Dict[str, float]],
    station_elev_m: float = 1159.0,
) -> DailyWeatherSeries:
    """Calibrate an Open-Meteo DailyWeatherSeries with real AEMET mountain station measurements."""
    if not aemet_by_date:
        return base_series

    precip = base_series.precip_mm.copy()
    temp_2m = base_series.temp_2m_c.copy()
    temp_min = (
        base_series.temp_min_c.copy()
        if base_series.temp_min_c is not None
        else (base_series.temp_2m_c - 4.0).copy()
    )
    soil_temp = base_series.soil_temp_c.copy()
    wind = base_series.wind_kmh.copy()

    lapse_shift = -0.0065 * (station_elev_m - base_series.ref_elevation_m)
    matched = 0
    for idx, d_str in enumerate(base_series.dates):
        rec = aemet_by_date.get(d_str)
        if not rec:
            # Keep unmatched dates referenced consistently to station_elev_m
            temp_2m[idx] = temp_2m[idx] + lapse_shift
            temp_min[idx] = temp_min[idx] + lapse_shift
            soil_temp[idx] = soil_temp[idx] + lapse_shift
            continue
        matched += 1
        if "precip_mm" in rec:
            precip[idx] = rec["precip_mm"]
        if "temp_2m_c" in rec:
            expected_at_station = temp_2m[idx] + lapse_shift
            delta_t_true = rec["temp_2m_c"] - expected_at_station
            temp_2m[idx] = rec["temp_2m_c"]
            # Shift soil temp cleanly to station elevation + 60% of true synoptic/local thermal residual
            soil_temp[idx] = soil_temp[idx] + lapse_shift + 0.6 * delta_t_true
        else:
            temp_2m[idx] = temp_2m[idx] + lapse_shift
            soil_temp[idx] = soil_temp[idx] + lapse_shift
        if "temp_min_c" in rec:
            temp_min[idx] = rec["temp_min_c"]
        else:
            temp_min[idx] = temp_min[idx] + lapse_shift
        if "wind_kmh" in rec:
            wind[idx] = rec["wind_kmh"]

    if matched == 0:
        return base_series

    return DailyWeatherSeries(
        dates=base_series.dates,
        precip_mm=precip,
        temp_2m_c=temp_2m,
        soil_temp_c=soil_temp,
        soil_moisture=base_series.soil_moisture.copy(),
        wind_kmh=wind,
        et0_mm=base_series.et0_mm.copy(),
        ref_elevation_m=station_elev_m,
        source=f"aemet+{base_series.source}",
        temp_min_c=temp_min,
        wind_dir_deg=base_series.wind_dir_deg.copy() if base_series.wind_dir_deg is not None else None,
    )
