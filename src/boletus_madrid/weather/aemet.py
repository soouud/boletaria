"""AEMET OpenData REST client and Open-Meteo fusion helpers (requires AEMET_API_KEY)."""

import base64
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import numpy as np
import requests

from ..config import DATA_DIR, load_dotenv_if_present
from ..storage.supabase_data import documents_from_env
from .open_meteo import SOIL_MOISTURE_DAILY_MEMORY, SOIL_MOISTURE_PER_MM, DailyWeatherSeries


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

    def __init__(self, api_key: Optional[str] = None, timeout: float = 15.0, max_attempts: int = 3):
        load_dotenv_if_present()
        self.api_key = (api_key or os.environ.get("AEMET_API_KEY") or "").strip() or None
        self.timeout = timeout
        self.max_attempts = max(1, int(max_attempts))

    @property
    def is_configured(self) -> bool:
        if not bool(self.api_key and self.api_key.strip()):
            return False
        exp_info = get_aemet_key_expiry(self.api_key)
        return not exp_info.get("is_expired", False)

    def _http_get_bytes(self, url: str, headers: Optional[Dict[str, str]] = None) -> bytes:
        last_exc: Optional[Exception] = None
        attempts = self.max_attempts
        for attempt in range(attempts):
            try:
                resp = requests.get(url, headers=headers or {}, timeout=self.timeout)
                if resp.status_code == 429 and attempt < attempts - 1:
                    time.sleep(2.5 * (attempt + 1))
                    continue
                resp.raise_for_status()
                return resp.content
            except requests.exceptions.SSLError:
                cmd = ["/usr/bin/curl", "-fsSL", "--max-time", str(int(max(self.timeout, 5)))]
                for k, v in (headers or {}).items():
                    cmd.extend(["-H", f"{k}: {v}"])
                cmd.append(url)
                res = subprocess.run(cmd, check=True, stdout=subprocess.PIPE)
                return res.stdout
            except requests.exceptions.RequestException as exc:
                last_exc = exc
                if attempt < attempts - 1:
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


_AEMET_SETTLE_DAYS = 10
_AEMET_RECENT_TTL_S = 3 * 3600
_AEMET_HOURLY_TTL_S = 3600
# Hours (out of 24) a station must report before a day counts as observed
_MIN_HOURS_FULL_DAY = 22


def _update_hourly_archive(client: "AEMETClient", idema: str, cdir: Path) -> Dict[str, Dict[str, float]]:
    """Merge the last-24h observations into a small rolling hourly file and return it.

    The API only serves a ~24h window, so a single call never covers a whole calendar day unless
    it runs around midnight. Accumulating consecutive daily calls completes yesterday.
    Keys are interval END hours in UTC (`fint`), 'YYYY-MM-DDTHH'.
    """
    path = cdir / f"aemet_hourly_{idema}.json"
    shared_key = f"aemet-horas:{idema}"
    hours: Dict[str, Dict[str, float]] = {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            hours = loaded
            if time.time() - path.stat().st_mtime < _AEMET_HOURLY_TTL_S:
                return hours
    except (OSError, json.JSONDecodeError):
        pass
    # The disk of Cloud Run starts empty every day, and yesterday's first hours are only in yesterday's call
    shared, version = _shared_hours(shared_key)
    hours = {**shared, **hours}
    try:
        rows = client.get_current_observations(idema)
    except Exception:
        return hours
    for rec in rows or []:
        key = str(rec.get("fint", ""))[:13]
        if len(key) != 13:
            continue
        vals = {k: parse_aemet_float(rec.get(k)) for k in ("prec", "ta", "tamin", "vv")}
        clean = {k: v for k, v in vals.items() if v is not None}
        if clean:
            hours[key] = {**hours.get(key, {}), **clean}
    floor = (date.today() - timedelta(days=_AEMET_SETTLE_DAYS)).isoformat()
    hours = {k: v for k, v in sorted(hours.items()) if k >= floor}
    try:
        tmp = path.with_suffix(f".tmp.{os.getpid()}.{threading.get_ident()}")
        tmp.write_text(json.dumps(hours), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass
    if hours != shared:
        _share_hours(shared_key, hours, version)
    return hours


def _shared_hours(key: str) -> Tuple[Dict[str, Dict[str, float]], int]:
    """Hours other servers and earlier runs already collected. Empty when the app stores its data on disk."""
    try:
        documents = documents_from_env()
        data, version = documents.get(key) if documents is not None else (None, 0)
    except Exception:
        return {}, -1
    return dict((data or {}).get("hours") or {}), version


def _share_hours(key: str, hours: Dict[str, Dict[str, float]], version: int) -> None:
    """Best effort: if another server saved first, its hours are just as good."""
    if version < 0:
        return
    try:
        documents = documents_from_env()
        if documents is not None:
            documents.put(key, {"hours": hours}, version)
    except Exception:
        pass


def _daily_from_hourly(hours: Dict[str, Dict[str, float]]) -> Dict[str, Dict[str, float]]:
    """Aggregate hourly records to daily values, variable by variable, for full days only."""
    by_day: Dict[str, List[Dict[str, float]]] = defaultdict(list)
    for key, vals in hours.items():
        try:
            end = datetime.strptime(key, "%Y-%m-%dT%H")
        except ValueError:
            continue
        # The 00 UTC record closes the previous day
        by_day[(end - timedelta(hours=1)).date().isoformat()].append(vals)

    out: Dict[str, Dict[str, float]] = {}
    for d_str, rows in by_day.items():
        prec = [r["prec"] for r in rows if "prec" in r]
        ta = [r["ta"] for r in rows if "ta" in r]
        tmin = [r.get("tamin", r.get("ta")) for r in rows if "tamin" in r or "ta" in r]
        vv = [r["vv"] for r in rows if "vv" in r]
        entry: Dict[str, float] = {}
        if len(prec) >= _MIN_HOURS_FULL_DAY:
            entry["precip_mm"] = float(sum(prec))
        if len(ta) >= _MIN_HOURS_FULL_DAY:
            entry["temp_2m_c"] = float(np.mean(ta))
        if len(tmin) >= _MIN_HOURS_FULL_DAY:
            entry["temp_min_c"] = float(min(tmin))
        if len(vv) >= _MIN_HOURS_FULL_DAY:
            entry["wind_kmh"] = float(np.mean(vv)) * 3.6
        if entry:
            out[d_str] = entry
    return out


def fetch_aemet_daily_summary(
    idema: str,
    target_date: str,
    lookback_days: int = 28,
    api_key: Optional[str] = None,
    cache_dir: Optional[Path] = None,
    timeout: float = 15.0,
    max_attempts: int = 3,
) -> Dict[str, Dict[str, float]]:
    """Fetch and normalize daily AEMET records (climatology + last-24h conventional) keyed by YYYY-MM-DD."""
    client = AEMETClient(api_key=api_key, timeout=timeout, max_attempts=max_attempts)
    if not client.is_configured:
        return {}

    start = date.fromisoformat(target_date) - timedelta(days=lookback_days)
    target = min(date.fromisoformat(target_date), date.today())
    if start >= date.today():
        return {}
    start_iso = start.isoformat()
    today_iso = date.today().isoformat()
    cdir = cache_dir or (DATA_DIR / "weather_cache")
    cdir.mkdir(parents=True, exist_ok=True)
    cache_file = cdir / f"aemetd2_{idema}_{start}_{target}.json"
    # Validated climatology arrives ~4 days late, so recent windows keep improving: refresh them.
    is_recent = (date.today() - target).days <= _AEMET_SETTLE_DAYS

    def _clean(data: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
        # Today is never a complete observed day
        return {
            k: v
            for k, v in data.items()
            if isinstance(v, dict) and len(k) == 10 and start_iso <= k < today_iso
        }

    # "aemetd2": files written before partial days were rejected ("aemet_") are ignored on purpose.
    # Any same-target file starting on or before `start` is valid (e.g. 35d sync covering a 28d request)
    stale: Dict[str, Dict[str, float]] = {}
    stale_validated: set[str] = set()
    for cand in [cache_file] + sorted(cdir.glob(f"aemetd2_{idema}_*_{target}.json")):
        try:
            if not cand.exists() or cand.stem.split("_")[-2] > start_iso:
                continue
            data = json.loads(cand.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not data:
                continue
            age_s = time.time() - cand.stat().st_mtime
        except (OSError, json.JSONDecodeError, ValueError, IndexError):
            continue
        if not is_recent or age_s < _AEMET_RECENT_TTL_S:
            return _clean(data)
        if not stale:
            stale = _clean(data)
            raw_val = data.get("_validated_dates")
            if isinstance(raw_val, list):
                stale_validated = {str(d) for d in raw_val}
            else:
                # Legacy cache without provenance metadata: treat cached entries conservatively as validated
                stale_validated = set(stale.keys())

    records_by_date: Dict[str, Dict[str, float]] = {}
    validated_dates: set[str] = set()

    # 1. Hourly observations: only days whose 24 h are (almost) fully covered
    if is_recent:
        hourly = _update_hourly_archive(client, idema, cdir)
        records_by_date.update(_daily_from_hourly(hourly))

    # 2. Validated daily climatology (~4-day publication lag) always wins over hourly aggregates
    try:
        daily_raw = client.get_station_daily(idema, start_iso, target.isoformat())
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
                records_by_date[d_str] = {**records_by_date.get(d_str, {}), **entry}
                validated_dates.add(d_str)
    except Exception:
        # Climatology endpoint down: preserve previously validated climatology days from stale cache,
        # while letting fresher hourly aggregates override stale provisional hourly records.
        merged: Dict[str, Dict[str, float]] = {**stale, **records_by_date}
        for d_str, srec in stale.items():
            if d_str in stale_validated:
                merged[d_str] = {**records_by_date.get(d_str, {}), **srec}
                validated_dates.add(d_str)
            elif d_str in records_by_date:
                merged[d_str] = {**srec, **records_by_date[d_str]}
        records_by_date = merged

    records_by_date = _clean(records_by_date)
    if not records_by_date:
        return stale

    # Several stations are fetched at once and two zones can share one: each thread needs its own file
    tmp_file = cache_file.with_suffix(f".tmp.{os.getpid()}.{threading.get_ident()}")
    payload_to_save: Dict[str, Any] = dict(records_by_date)
    payload_to_save["_validated_dates"] = sorted(validated_dates & set(records_by_date))
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(payload_to_save, f)
    os.replace(tmp_file, cache_file)
    return records_by_date


def fetch_aemet_forecast_7d(
    ine_code: str,
    api_key: Optional[str] = None,
    cache_dir: Optional[Path] = None,
) -> Dict[str, Dict[str, float]]:
    """Fetch 7-day AEMET municipal forecast (mean temp, wind, max precip probability).

    Values refer to the TOWN's altitude, not to the zone's reference station (e.g. Cercedilla ~1190 m
    vs. Puerto de Navacerrada 1894 m, ~4.6 C apart). Never pass them to `fuse_aemet_with_open_meteo`.
    """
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


# Station blend. Chosen on 484 mountain cases with the station hidden (docs/knowledge/meteo/CINCO_ESTACIONES.md):
# against the single reference station, 30-day rain error -19 %, mean temperature -18 %, minimum -16 %.
_BLEND_POWER = 1.5
_BLEND_KM_PER_1000M = 30.0  # 1,000 m of altitude difference count as 30 km
_BLEND_MIN_KM = 3.0
_BLEND_LAPSE_C_PER_M = {"temp_2m_c": 0.0060, "temp_min_c": 0.0040}  # minimums vary less with altitude


def station_weights(stations: List[Dict[str, Any]], lat: float, lon: float, ref_elev_m: float) -> Dict[str, float]:
    """Relative weight of each station for a zone centre at the reference altitude."""
    out: Dict[str, float] = {}
    for st in stations:
        dy = (float(st["lat"]) - lat) * 111.2
        dx = (float(st["lon"]) - lon) * 111.2 * float(np.cos(np.radians(lat)))
        dz = (float(st["elev_m"]) - ref_elev_m) / 1000.0 * _BLEND_KM_PER_1000M
        out[str(st["idema"])] = max(float(np.sqrt(dx * dx + dy * dy + dz * dz)), _BLEND_MIN_KM) ** -_BLEND_POWER
    return out


def blend_station_days(
    days_by_station: Dict[str, Dict[str, Dict[str, float]]],
    stations: List[Dict[str, Any]],
    lat: float,
    lon: float,
    ref_elev_m: float,
) -> Dict[str, Dict[str, float]]:
    """One daily record per date from several stations, expressed at the reference altitude.

    Each variable uses the stations that measured it that day, so a gap in one station never
    becomes a zero nor removes the day.
    """
    weights = station_weights(stations, lat, lon, ref_elev_m)
    elev = {str(st["idema"]): float(st["elev_m"]) for st in stations}
    acc: Dict[str, Dict[str, List[float]]] = {}
    for idema, days in days_by_station.items():
        if idema not in weights:
            continue
        for d_str, rec in days.items():
            for var, val in rec.items():
                adj = float(val) + _BLEND_LAPSE_C_PER_M.get(var, 0.0) * (elev[idema] - ref_elev_m)
                if not np.isfinite(adj):
                    continue
                tot = acc.setdefault(d_str, {}).setdefault(var, [0.0, 0.0])
                tot[0] += weights[idema] * adj
                tot[1] += weights[idema]
    out = {d: {v: s / w for v, (s, w) in vals.items()} for d, vals in sorted(acc.items())}
    whole = sum(weights.values())
    for d, vals in acc.items():
        # How much of the network this day's rain comes from; a day without rain data is barely a measured day
        out[d]["station_share"] = round(vals["precip_mm"][1] / whole, 3) if "precip_mm" in vals else 0.01
    return out


def fetch_zone_station_days(
    zone_cfg: Any,
    target_date: str,
    fetch: Optional[Callable[..., Dict[str, Dict[str, float]]]] = None,
    max_workers: int = 2,
    **fetch_kwargs: Any,
) -> Dict[str, Dict[str, float]]:
    """Observed days for a zone: blend of its `stations`, or the reference station alone if it has none.

    A station that fails is skipped: the rest still describe the day.
    """
    fetch = fetch or fetch_aemet_daily_summary
    ref = getattr(zone_cfg, "ref_station", None) or {}
    stations = getattr(zone_cfg, "stations", None) or []
    if not stations:
        return dict(fetch(ref["idema"], target_date, **fetch_kwargs)) if ref else {}

    def _one(st: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
        try:
            return dict(fetch(str(st["idema"]), target_date, **fetch_kwargs))
        except Exception:
            return {}

    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(stations)))) as pool:
        days = dict(zip([str(st["idema"]) for st in stations], pool.map(_one, stations)))
    bb = zone_cfg.bbox_wgs84
    return blend_station_days(
        days,
        stations,
        lat=0.5 * (bb.min_lat + bb.max_lat),
        lon=0.5 * (bb.min_lon + bb.max_lon),
        ref_elev_m=float(ref.get("elev_m", stations[0]["elev_m"])),
    )


def fuse_aemet_with_open_meteo(
    base_series: DailyWeatherSeries,
    aemet_by_date: Dict[str, Dict[str, float]],
    station_elev_m: float = 1159.0,
) -> DailyWeatherSeries:
    """Calibrate an Open-Meteo DailyWeatherSeries with real AEMET mountain station measurements.

    The result is always at `station_elev_m`, also when no day matches: the frost and rain corrections of the
    forecast were learnt at that altitude.
    """
    precip = base_series.precip_mm.copy()
    temp_2m = base_series.temp_2m_c.copy()
    temp_min = (
        base_series.temp_min_c.copy()
        if base_series.temp_min_c is not None
        else (base_series.temp_2m_c - 4.0).copy()
    )
    soil_temp = base_series.soil_temp_c.copy()
    soil_moist = base_series.soil_moisture.copy()
    wind = base_series.wind_kmh.copy()

    lapse_shift = -0.0065 * (station_elev_m - base_series.ref_elevation_m)
    share = np.zeros(len(base_series.dates)) if base_series.station_share is None else base_series.station_share.astype(np.float64).copy()
    matched = 0
    sm_delta = 0.0
    for idx, d_str in enumerate(base_series.dates):
        rec = aemet_by_date.get(d_str)
        # Rain the station measured but the model missed (or invented) wets/dries the soil and fades out,
        # also into the following forecast days
        rain_gap = float(rec["precip_mm"]) - float(base_series.precip_mm[idx]) if rec and "precip_mm" in rec else 0.0
        sm_delta = SOIL_MOISTURE_DAILY_MEMORY * sm_delta + SOIL_MOISTURE_PER_MM * rain_gap
        soil_moist[idx] = float(np.clip(float(soil_moist[idx]) + sm_delta, 0.06, 0.50))
        if not rec:
            # Keep unmatched dates referenced consistently to station_elev_m
            temp_2m[idx] = temp_2m[idx] + lapse_shift
            temp_min[idx] = temp_min[idx] + lapse_shift
            soil_temp[idx] = soil_temp[idx] + lapse_shift
            continue
        matched += 1
        share[idx] = float(rec.get("station_share", 1.0))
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

    return DailyWeatherSeries(
        dates=base_series.dates,
        precip_mm=precip,
        temp_2m_c=temp_2m,
        soil_temp_c=soil_temp,
        soil_moisture=soil_moist,
        wind_kmh=wind,
        et0_mm=base_series.et0_mm.copy(),
        ref_elevation_m=station_elev_m,
        source=f"aemet+{base_series.source}" if matched and not base_series.source.startswith("aemet+") else base_series.source,
        temp_min_c=temp_min,
        wind_dir_deg=base_series.wind_dir_deg.copy() if base_series.wind_dir_deg is not None else None,
        station_share=share,
    )
