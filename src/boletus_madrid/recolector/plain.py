"""How Recolector+ says things in plain words, for people who go mushroom picking and do not read reports."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, Optional, Tuple

from . import dates

VERDICTS: Tuple[Tuple[float, str, str, str], ...] = (
    (60.0, "optimo", "Muy buen momento", "Muy buen momento para salir."),
    (35.0, "favorable", "Buen momento", "Buen momento, si eliges bien el sitio."),
    (18.0, "moderado", "Regular", "Regular: habrá que buscar mucho."),
    (float("-inf"), "bajo", "Mal momento", "Mal momento: mejor esperar."),
)
# What the inspector calls each part of the score -> what is holding the place back
_WEAK_POINT = {
    "Incendio reciente": "que el monte se recupere del incendio", "Pendiente": "un terreno con menos pendiente",
    "Heladas recientes": "que deje de helar", "Viento seco": "que pare el viento seco",
    "Huésped vegetal": "el tipo de bosque", "Altitud": "la altitud", "Cobertura dosel (FCC)": "lo cerrado o abierto del bosque",
    "pH suelo": "el tipo de suelo", "Humedad edáfica": "la humedad del suelo", "Temperatura suelo": "la temperatura del suelo",
    "Lluvia acumulada (25 días)": "la lluvia", "Lluvia de las últimas semanas": "la lluvia",
    "Temperatura de las últimas semanas": "la temperatura", "Choque térmico": "que aún no ha refrescado tras la lluvia",
    "Estacionalidad": "la época del año", "Últimos tres meses": "cómo han venido los últimos tres meses",
}


def verdict(max_pct: float) -> Tuple[str, str]:
    return next((key, label) for floor, key, label, _ in VERDICTS if max_pct >= floor)


def day(iso: str) -> str:
    return dates.long_date(date.fromisoformat(str(iso)[:10]))


def pct(value: float) -> str:
    return f"{float(value):.0f} %"


def species(ctx: Dict[str, Any]) -> str:
    """«Níscalo», but «Boletus edulis»: the common names of the Boletus are shared between them."""
    scientific, common = str(ctx["species_name"]), str(ctx.get("species_common_name") or "")
    return scientific if scientific.startswith("Boletus") or not common else common.split("/")[0].strip()


def heading(ctx: Dict[str, Any]) -> str:
    return f"**{species(ctx)} en {ctx['zone_name']} — {day(ctx['date'])}**"


def host(label: Any) -> str:
    text = str(label or "").split(" (")[0].split(" / ")[0].strip()
    return text[:1].lower() + text[1:]


def metres(value: float) -> str:
    return f"{float(value):,.0f}".replace(",", ".") + " m"


def state(m: Dict[str, Any]) -> str:
    best, mean = float(m["max_suitability_pct"]), float(m["mean_suitability_pct"])
    phrase = next(text for floor, _, _, text in VERDICTS if best >= floor)
    out = f"**{phrase}** En los mejores sitios las condiciones llegan al {pct(best)}"
    if best >= 35.0 and mean * 3 < best:
        out += f", pero hay pocos así: la media de la comarca es del {pct(mean)}"
    return out + "."


def good_ground(m: Dict[str, Any]) -> str:
    ha = float(m["optimal_harvestable_ha"])
    if ha < 1.0:
        return ""
    rounded = round(ha, -2) if ha >= 1000 else round(ha, -1) if ha >= 100 else round(ha)
    return f"Con buenas condiciones y sin estar prohibido hay unas {rounded:,.0f}".replace(",", ".") + " hectáreas."


def rain(mm: float) -> str:
    amount = "bastante" if mm >= 45.0 else "normal" if mm >= 22.0 else "poca"
    return f"{mm:.0f} litros por metro cuadrado en 25 días ({amount})"


def soil(temp_c: float, moisture: float) -> str:
    warmth = "frío" if temp_c < 5.0 else "buena temperatura" if temp_c <= 17.5 else "todavía cálido"
    wet = "húmedo" if moisture >= 0.25 else "con humedad normal" if moisture >= 0.17 else "seco"
    return f"a {temp_c:.0f} °C ({warmth}) y {wet}"


def summary(rain_mm: float, temp_c: float, moisture: float) -> str:
    """The same in a few words, for the data that goes to the language model."""
    return ", ".join((
        "bastante lluvia" if rain_mm >= 45.0 else "lluvia normal" if rain_mm >= 22.0 else "poca lluvia",
        "suelo frío" if temp_c < 5.0 else "suelo a buena temperatura" if temp_c <= 17.5 else "suelo todavía cálido",
        "suelo húmedo" if moisture >= 0.25 else "humedad normal" if moisture >= 0.17 else "suelo seco"))


def weather(m: Dict[str, Any]) -> str:
    return (f"- **Lluvia:** {rain(float(m['rain_25d_mm']))}.\n"
            f"- **Suelo:** {soil(float(m['soil_temp_c']), float(m['soil_moisture_m3m3']))}.")


def trend(forecast: Dict[str, Any]) -> str:
    label = str(forecast.get("trend_label") or "")  # written by the engine: «En ascenso», «En descenso» or «Estable»
    return "va a mejor" if label.startswith("En ascenso") else "va a peor" if label.startswith("En descenso") else "seguirá parecido"


def best_day(forecast: Dict[str, Any]) -> str:
    peak = forecast.get("peak_day")
    return f"El mejor día sería el {day(peak['date'])}." if peak else ""


def is_made_up(scenario: Any) -> bool:
    """An example autumn, a drought… chosen to try the map: not the weather of any real day."""
    return scenario != "live" and not str(scenario or "").startswith("climatology")


MADE_UP_NOTE = "**Ojo: este tiempo es de ejemplo, no el real.** Para saber cómo está el monte, elige el tiempo real."


def frost(ctx: Dict[str, Any]) -> str:
    """Nights below zero. Several days ahead a good part of them is missed, so «no» is never said flatly (HELADAS.md)."""
    days = [d for d in (ctx.get("forecast") or {}).get("days") or [] if d.get("temp_min_c") is not None]
    if not days or is_made_up(ctx.get("scenario")):
        return ""
    if ctx["scenario"] != "live":
        usual = "es habitual que hiele" if days[0]["temp_min_c"] <= 0 else "no suele helar"
        return f"en esas fechas {usual}."
    cold = [dates.long_date(date.fromisoformat(d["date"])).rsplit(" de ", 1)[0] for d in days if d["temp_min_c"] <= 0]
    if not cold:
        return "no se esperan, aunque a varios días vista alguna se escapa."
    return "puede helar el " + (cold[0] if len(cold) == 1 else ", el ".join(cold[:-1][:2]) + (" y más noches después" if len(cold) > 3 else f" y el {cold[-1]}")) + "."


def weak_point(factor: Any, species: Optional[str] = None) -> str:
    if str(factor) == "Huésped vegetal" and str(species or "").strip().lower() == "cardo":
        return "que no es pastizal abierto"
    return _WEAK_POINT.get(str(factor), str(factor).lower())


def marked_point(pt: Dict[str, Any], species: Optional[str] = None) -> str:
    return (f"El punto que has marcado, a {metres(pt['elevation_m'])} ({host(pt['host_label'])}), se queda en el {pct(pt['suitability_pct'])}. "
            f"Lo que más le falta: {weak_point(pt['limiting_factor'], species=species)}.")


def spot(sector: Dict[str, Any]) -> str:
    """«a 1.282 m, en pastizal seco. Condiciones: 51 %»"""
    score = sector.get("point_suitability_pct", sector.get("mean_suitability_pct", 0.0))
    where = f", en {host(sector['host_label'])}" if sector.get("host_label") else ""
    return f"a {metres(sector['elev_m'])}{where}. Condiciones: {pct(score)}"
