"""«¿Dónde voy este fin de semana?»: the comarcas in order, in words, with whether one may gather there."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..geo.crs import utm30n_to_wgs84
from .engine import _classify_weather_mode
from .findings import use_findings
from .suitability import is_off_season

# Limits for the whole comarca, not for its best corner as in the calendar: in a good autumn every comarca has one.
# The dry October of 2017 stays below 50 everywhere. The figure is not sent: it reads as the chance of finding mushrooms.
LEVELS = ((70.0, "bueno", "Buen momento"), (50.0, "regular", "Regular"), (0.0, "flojo", "Flojo"))
MIN_HABITAT_HA = 100.0
OFF_SEASON = ("fuera", "Fuera de temporada")
COMPARE_MARGIN = 10.0
_MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
_DAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def weekend_days(today: date) -> List[date]:
    """The weekend being planned: the one under way, or the next one. On a Sunday only that Sunday is left."""
    if today.weekday() == 6:
        return [today]
    saturday = today + timedelta(days=5 - today.weekday())
    return [saturday, saturday + timedelta(days=1)]


def day_text(day: date) -> str:
    return f"{_DAYS[day.weekday()]} {day.day} de {_MONTHS[day.month - 1]}"


def title_text(days: List[date]) -> str:
    if len(days) == 1:
        return day_text(days[0]).capitalize()
    a, b = days
    first = f"{_DAYS[a.weekday()]} {a.day}" if a.month == b.month else day_text(a)
    return f"{first} y {day_text(b)}".capitalize()


def level_for(pct: float) -> Tuple[str, str]:
    return next((key, label) for floor, key, label in LEVELS if pct >= floor)


def _score(zone_eng: Any, species: str, day: date, **weather: Any) -> Tuple[float, Optional[Tuple[int, int]]]:
    """How the good, allowed woodland of the comarca is doing (its third quartile), and the best cell of it."""
    iso = day.isoformat()
    res = zone_eng.evaluate(species=species, target_date=iso, **weather)
    good = (zone_eng.legal_grid(iso) != 0) & (res["static_habitat"] >= 0.5)
    if good.sum() * zone_eng.grid.resolution_m**2 / 10_000.0 < MIN_HABITAT_HA:
        return 0.0, None
    final = res["final_suitability"]
    r, c = np.unravel_index(int(np.argmax(np.where(good, final, -1.0))), final.shape)
    return round(float(np.percentile(final[good], 75)) * 100.0, 1), (int(r), int(c))


def _compared(pct: float, usual: float, from_forecast: bool) -> str:
    if not from_forecast:
        return ""
    if pct >= usual + COMPARE_MARGIN:
        return "Mejor de lo normal para estas fechas"
    if pct <= usual - COMPARE_MARGIN:
        return "Peor de lo normal para estas fechas"
    return "Lo normal para estas fechas"


def _next_season(profiles: Dict[str, Any], start: date) -> Optional[Dict[str, str]]:
    """First species to come back, when nothing is in season."""
    for ahead in range(1, 366):
        day = start + timedelta(days=ahead)
        for profile in profiles.values():
            if not is_off_season(day.timetuple().tm_yday, profile):
                return {"species_name": _plain_name(profile), "month": _MONTHS[day.month - 1]}
    return None


def zone_weekend(zone_id: str, zone_eng: Any, days: List[date], today: date) -> Dict[str, Any]:
    from ..recolector import places  # the permit sentences live with the assistant that also says them

    first = days[0]
    options: List[Dict[str, Any]] = []
    for species, profile in zone_eng.profiles.items():
        in_season = [d for d in days if not is_off_season(d.timetuple().tm_yday, profile)]
        if not in_season:
            continue
        scored = [(*_score(zone_eng, species, d, scenario="climatology", use_live_weather=True, base_date=today.isoformat()), d)
                  for d in in_season]
        pct, cell, day = max(scored, key=lambda s: s[0])
        if cell is not None:
            options.append({"species": species, "pct": pct, "cell": cell, "day": day, "profile": profile,
                            "trial": profile.get("validation_stage") == "modelo_ecologico"})
    # Within the same level, a species already checked goes before one still on trial
    ranks = [key for _, key, _ in LEVELS]
    options.sort(key=lambda o: (ranks.index(level_for(o["pct"])[0]), o["trial"], -o["pct"]))

    whole = np.ones((zone_eng.grid.height, zone_eng.grid.width), dtype=bool)
    access = places.access_summary(zone_eng, whole, first.isoformat())
    out: Dict[str, Any] = {
        "zone_id": zone_id,
        "zone_name": getattr(zone_eng.cfg, "short_name", "") or getattr(zone_eng.cfg, "name", zone_id),
        **_access_in_short(access),
        "level": OFF_SEASON[0], "level_label": OFF_SEASON[1], "species": None, "species_name": "", "trial": False, "compared": "",
        "others": [], "permit": None, "studio_url": f"/studio?zone={zone_id}&date={first.isoformat()}", "_pct": -1.0,
    }
    if not options:
        return out
    best = options[0]
    weather = zone_eng._get_weather_for_date(
        best["day"].isoformat(), scenario="climatology", use_live_weather=True, base_date=today.isoformat())
    from_forecast = _classify_weather_mode(weather.source).startswith(("live", "cache"))
    level, label = level_for(best["pct"])
    usual_pct = (
        _score(zone_eng, best["species"], best["day"], scenario="climatology_10y")[0]
        if from_forecast
        else 0.0
    )
    out.update(
        _pct=best["pct"], level=level, level_label=label, species=best["species"],
        species_name=_plain_name(best["profile"]), trial=best["trial"],
        from_forecast=from_forecast,
        compared=_compared(best["pct"], usual_pct, from_forecast),
        others=[_plain_name(o["profile"]) for o in options[1:] if level_for(o["pct"])[0] == level and level != "flojo"][:3],
        studio_url=f"/studio?zone={zone_id}&species={best['species']}&date={best['day'].isoformat()}",
    )
    r, c = best["cell"]
    info = zone_eng.legal_info(r, c, best["day"].isoformat())
    if info.get("permit_tokens") and info.get("permit_url"):
        # `plan` only if it is sold online: with it, the app helps to fill in the form
        out["permit"] = {"where": str(info.get("municipality") or ""), "url": str(info["permit_url"]), "plan": info.get("permit_plan")}
    x, y = zone_eng.grid.rowcol_to_xy(np.array([r]), np.array([c]))
    lon, lat = utm30n_to_wgs84(x[0], y[0])
    out["studio_url"] += f"&lon={float(lon):.5f}&lat={float(lat):.5f}&inspect=1"
    return out


def _access_in_short(acc: Dict[str, Any]) -> Dict[str, Any]:
    """Whether one may gather there, in one short sentence, and what to watch out for."""
    s = acc["shares"]
    if s["prohibido"] + s["otono"] >= 97:
        return {"access": "Estos días está prohibido recolectar.", "warnings": []}
    if s["coto"] >= 60:
        text = "Necesitas permiso."
    elif s["coto"] >= 15:
        text = "Según el sitio, necesitas permiso."
    elif s["sin_confirmar"] >= s["sin_coto"]:
        text = "Pregunta antes de ir: no está confirmado si hace falta permiso."
    else:
        text = "No consta ningún coto, pero puede ser finca privada."
    warnings = []
    if acc["burnt_pct"] >= 30:
        warnings.append(f"Ha ardido el {acc['burnt_pct']:.0f} % del terreno.")
    if s["prohibido"] + s["otono"] >= 3:
        text += " Hay zonas prohibidas, marcadas en el mapa."
    return {"access": text, "warnings": warnings}


def _plain_name(profile: Dict[str, Any]) -> str:
    """«Níscalo», not «Níscalo / Mízcalo / Robellón». The Boletus keep their scientific name: their common ones are shared."""
    if str(profile.get("group")) == "boletus":
        return str(profile["scientific_name"])
    return str(profile["common_name"]).split("/")[0].strip()


def build_weekend(engines: Dict[str, Any], today: date) -> Dict[str, Any]:
    days = weekend_days(today)
    items = list(engines.items())

    def for_everybody(item: Tuple[str, Any]) -> Dict[str, Any]:
        with use_findings(None):  # a thread does not inherit whose findings the request uses
            return zone_weekend(*item, days, today)

    with ThreadPoolExecutor(max_workers=max(1, min(2, len(items)))) as pool:
        zones = list(pool.map(for_everybody, items))
    zones.sort(key=lambda z: (-z["_pct"], z["zone_id"]))
    in_season = any(z["species"] for z in zones)
    with_forecast = [z.get("from_forecast", True) for z in zones if z["species"]]
    for z in zones:
        z.pop("_pct")
    first = next(iter(engines.values()))
    return {
        "title": title_text(days),
        "days": [d.isoformat() for d in days],
        "zones": zones,
        "in_season": in_season,
        "from_forecast": any(with_forecast),
        "all_from_forecast": all(with_forecast),
        "next_season": None if in_season else _next_season(first.profiles, days[-1]),
    }
