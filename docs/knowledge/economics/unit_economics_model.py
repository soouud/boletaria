#!/usr/bin/env python3
"""SUSTITUIDO (enero de 2027): las cuentas vigentes están en PLAN_NUMEROS.xlsx y scripts/generate_business_plan.py.

Modelo económico, estacional y de unit economics a 36 meses para Boletaria.

Usa exclusivamente la biblioteca estándar de Python para garantizar
reproducibilidad total sin dependencias externas.

Ejecución:
    python3 docs/knowledge/economics/unit_economics_model.py

Genera:
    docs/knowledge/economics/scenarios_summary.json
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List


MONTH_NAMES = [
    "Ene", "Feb", "Mar", "Abr", "May", "Jun",
    "Jul", "Ago", "Sep", "Oct", "Nov", "Dic",
]

# Perfil estacional mensual de demanda en España (suma = 1.000).
# Calibrado a partir de citas empíricas GBIF Madrid (data/validation/gbif_boletus_madrid_all.json:
# Oct 33.5%, Nov 25.1%, May-Jun 30.2%, resto 11.2%) suavizado a escala nacional multiespecie
# (níscalo/Pirineo en Sep, sur/mediterráneo en Dic, tráfico de planificación/cuaderno en valles).
SEASONAL_DEMAND_WEIGHTS = [
    0.018,  # Ene - valle invernal
    0.015,  # Feb - mínimo anual
    0.022,  # Mar - inicio primavera temprana
    0.048,  # Abr - lluvias primaverales / pre-boletus
    0.085,  # May - pico secundario primavera (B. pinophilus / reticulatus)
    0.077,  # Jun - cierre florada primavera y alta montaña
    0.025,  # Jul - valle estival seco
    0.030,  # Ago - tormentas tardías Pirineo/norte y preparación
    0.115,  # Sep - pre-temporada, alertas de lluvia, Pirineo/norte
    0.275,  # Oct - PICO EXTREMO (3,3x media mensual; 18,3x mínimo de febrero)
    0.215,  # Nov - segundo mes pico (Oct+Nov = 49,0%; Sep-Nov = 60,5%)
    0.075,  # Dic - cola mediterránea/sur y regalos de pases anuales
]

# Distribución empírica de citas GBIF Boletus en Madrid (n=215) para referencia cruzada.
GBIF_MADRID_EMPIRICAL_PCT = [
    0.5, 0.0, 0.0, 0.0, 9.3, 20.9, 2.8, 0.9, 5.6, 33.5, 25.1, 1.4
]

# Fracción de la base acumulada de usuarios registrados que se activa cada mes (MAU / registrados).
SEASONAL_ACTIVATION_RATE = [
    0.07, 0.06, 0.09, 0.17, 0.28, 0.25,
    0.09, 0.11, 0.36, 0.62, 0.52, 0.22,
]

# Fiscalidad y pasarelas de pago (España, 2026)
VAT_RATE = 0.21  # IVA general España 21 %
APP_STORE_FEE_SMALL_BIZ = 0.15  # Apple / Google Small Business Program (< 1 M USD/año)
WEB_STRIPE_FEE = 0.025  # Stripe tarjeta europea + gestión facturación
MOBILE_SHARE_B2C = 0.70  # 70 % compras in-app iOS/Android, 30 % web directa
BLENDED_FEE_B2C = MOBILE_SHARE_B2C * APP_STORE_FEE_SMALL_BIZ + (1.0 - MOBILE_SHARE_B2C) * WEB_STRIPE_FEE  # 11,25 %
PAYMENT_FEE_B2B = 0.015  # Stripe SEPA / transferencia B2B
MARKETPLACE_GROSS_TAKE_RATE = 0.09
MARKETPLACE_PAYMENT_ESCROW_COST = 0.018
MARKETPLACE_NET_TAKE_RATE = MARKETPLACE_GROSS_TAKE_RATE - MARKETPLACE_PAYMENT_ESCROW_COST  # 7,2 % neto

# Precios PVP publicados actualmente en web/negocio.html (IVA incluido en B2C)
PRICING_CURRENT = {
    "pro_monthly_pvp": 7.99,
    "pro_annual_pvp": 39.00,
    "pro_plus_monthly_pvp": 14.99,
    "pro_plus_annual_pvp": 89.00,
    # B2B: ex-IVA. Tarifas anualizadas realistas:
    # - Restaurantes / turismo rural / guías: 390 EUR/año (equiv. 59 EUR/mes x ~6,6 meses o cuota anual 32,5 EUR/mes)
    # - Cotos / Ayuntamientos (licencia SaaS + analítica + QR): 1.800 EUR/año (150 EUR/mes)
    "b2b_hospitality_annual_net": 390.0,
    "b2b_coto_annual_net": 1800.0,
}

# Costes unitarios verificados de APIs y cloud (dic 2026, tipo de cambio 1 USD = 0,92 EUR)
EUR_PER_USD = 0.92
API_COSTS = {
    # Router inteligente Recolector+: 80 % Gemini 3.5 Flash-Lite ($0,30/$2,50 por 1M tok)
    # + 20 % Gemini 3.8 Flash ($0,75/$3,75 por 1M tok), 2,2 turnos agénticos por pregunta,
    # 2.500 tokens entrada + 600 tokens salida por turno, +25 % margen reintentos/overhead.
    "llm_query_router_eur": 0.0078,
    # Escenario no optimizado: modelo flagship sin routing ni caché ($3,00/$15,00, 3,5 turnos)
    "llm_query_flagship_unopt_eur": 0.0540,
    # Boletáculo Vision v1.0 (ConvNeXt-Base):
    # - Serverless GPU NVIDIA L4 (Modal/RunPod ~$0,80/h = 0,736 EUR/h), batch + 20 MC-Dropout
    #   con 35 % utilización efectiva (~0,45 s GPU facturados/foto = 0,00009 EUR) + upload/API/storage -> 0,0012 EUR/foto
    "cv_photo_serverless_l4_eur": 0.0012,
    # - On-device cuantizado INT8 (CoreML / ONNX Runtime Mobile): solo telemetría mínima/sincro
    "cv_photo_on_device_eur": 0.0001,
    # - CPU AWS Fargate (4 vCPU, ~5 s para 20 MC passes, 40 % util): 0,0008 EUR compute + overhead
    "cv_photo_cpu_fargate_eur": 0.0022,
    # Tiles y mapas:
    # - Optimizado: Cloudflare R2 ($0,00/GB egress, $0,36/1M Class B) + MapLibre (0 EUR licencia)
    "tiles_per_active_user_r2_eur": 0.0008,
    # - No optimizado: Mapbox Mobile SDK ($4/1k MAU > 25k) + AWS CloudFront egress ($0,085/GB)
    "cloudfront_egress_per_gb_eur": 0.0782,
    "mapbox_per_1k_mau_over_25k_eur": 3.68,
    # Open-Meteo comercial (tarifa plana mensual por volumen de llamadas centralizadas)
    "open_meteo_standard_mo_eur": 26.68,  # $29/mes (1M calls/mes)
    "open_meteo_pro_mo_eur": 91.08,       # $99/mes (5M calls/mes)
}


def net_b2c_revenue(pvp_eur: float, fee_rate: float = BLENDED_FEE_B2C) -> float:
    """Convierte PVP con IVA 21 % a ingreso neto tras IVA y comisión de pasarela/store."""
    ex_vat = pvp_eur / (1.0 + VAT_RATE)
    return ex_vat * (1.0 - fee_rate)


@dataclass
class ScenarioConfig:
    name: str
    label: str
    annual_new_registrations: List[int]  # [Año 1, Año 2, Año 3]
    paid_conversion_rate: List[float]    # [Año 1, Año 2, Año 3]
    annual_plan_share: float             # % de nuevos B2C que eligen pase anual frente a mensual
    pro_plus_share: float                # % de B2C de pago que eligen Pro+ frente a Pro
    annual_renewal_rate: float           # % de anuales que renuevan a los 12 meses
    monthly_churn_peak: float            # churn mensual durante temporada (May-Jun, Sep-Nov)
    monthly_churn_cliff: float           # churn mensual en caídas post-pico (Dic, Ene, Jul)
    monthly_churn_valley: float          # churn mensual en valles (Feb, Mar, Abr, Ago)
    b2b_hospitality_end_year: List[int]  # clientes hostelería/guías/turismo rural al cierre de cada año
    b2b_cotos_end_year: List[int]        # cotos/ayuntamientos con licencia SaaS al cierre de cada año
    marketplace_gmv_annual: List[float]  # GMV anual realista (EUR) [Año 1, Año 2, Año 3]
    fixed_opex_monthly: List[float]      # equipo + SS + legal/RC + G&A por año (EUR/mes)
    cac_blended_b2c_eur: float           # CAC blended (orgánico + pago) por nuevo suscriptor de pago
    cac_b2b_eur: float                   # CAC comercial por cliente B2B
    pro_monthly_pvp: float = PRICING_CURRENT["pro_monthly_pvp"]
    pro_annual_pvp: float = PRICING_CURRENT["pro_annual_pvp"]
    pro_plus_monthly_pvp: float = PRICING_CURRENT["pro_plus_monthly_pvp"]
    pro_plus_annual_pvp: float = PRICING_CURRENT["pro_plus_annual_pvp"]
    season_pass_90d_pvp: float = 0.0     # >0 cuando sustituye al mensual por Pase Temporada 90 días
    drought_year2_autumn_factor: float = 1.0  # 1.0 normal; 0.60 para estrés de sequía otoñal (-40%)


SCENARIOS: Dict[str, ScenarioConfig] = {
    "conservador": ScenarioConfig(
        name="conservador",
        label="Conservador (adopción lenta, alta fricción estacional)",
        annual_new_registrations=[8_000, 22_000, 45_000],
        paid_conversion_rate=[0.050, 0.055, 0.060],
        annual_plan_share=0.58,
        pro_plus_share=0.12,
        annual_renewal_rate=0.42,
        monthly_churn_peak=0.22,
        monthly_churn_cliff=0.72,
        monthly_churn_valley=0.42,
        b2b_hospitality_end_year=[5, 18, 45],
        b2b_cotos_end_year=[0, 4, 10],
        marketplace_gmv_annual=[0.0, 80_000.0, 260_000.0],
        fixed_opex_monthly=[7_000.0, 11_500.0, 15_500.0],
        cac_blended_b2c_eur=17.0,
        cac_b2b_eur=140.0,
    ),
    "base": ScenarioConfig(
        name="base",
        label="Base (ejecución disciplinada, palancas estacionales activas)",
        annual_new_registrations=[15_000, 45_000, 95_000],
        paid_conversion_rate=[0.065, 0.075, 0.082],
        annual_plan_share=0.78,
        pro_plus_share=0.18,
        annual_renewal_rate=0.56,
        monthly_churn_peak=0.18,
        monthly_churn_cliff=0.65,
        monthly_churn_valley=0.38,
        b2b_hospitality_end_year=[10, 45, 120],
        b2b_cotos_end_year=[2, 10, 25],
        marketplace_gmv_annual=[0.0, 220_000.0, 750_000.0],
        fixed_opex_monthly=[8_500.0, 15_500.0, 22_500.0],
        cac_blended_b2c_eur=12.0,
        cac_b2b_eur=120.0,
    ),
    "optimista": ScenarioConfig(
        name="optimista",
        label="Optimista (acuerdos cotos, viralidad Vision e inicio UE Año 3)",
        annual_new_registrations=[25_000, 80_000, 185_000],
        paid_conversion_rate=[0.078, 0.088, 0.095],
        annual_plan_share=0.85,
        pro_plus_share=0.24,
        annual_renewal_rate=0.65,
        monthly_churn_peak=0.15,
        monthly_churn_cliff=0.55,
        monthly_churn_valley=0.32,
        b2b_hospitality_end_year=[20, 90, 230],
        b2b_cotos_end_year=[5, 20, 50],
        marketplace_gmv_annual=[40_000.0, 550_000.0, 1_800_000.0],
        fixed_opex_monthly=[11_000.0, 21_000.0, 32_000.0],
        cac_blended_b2c_eur=9.0,
        cac_b2b_eur=100.0,
    ),
}


def get_monthly_churn(month_idx_0: int, cfg: ScenarioConfig) -> float:
    """Devuelve la tasa de churn mensual según la fase estacional del calendario.

    Refleja el patrón 'alta en octubre, baja al cierre de noviembre/diciembre' y
    la caída post-primavera en julio.
    """
    # month_idx_0: 0=Ene .. 11=Dic
    if month_idx_0 in (4, 8, 9):  # May, Sep, Oct (meses de plena entrada/florada)
        return cfg.monthly_churn_peak
    if month_idx_0 in (5, 10):  # Jun, Nov (cierre de pico -> aumento de bajas)
        return min(0.85, (cfg.monthly_churn_peak + cfg.monthly_churn_cliff) * 0.52)
    if month_idx_0 in (11, 0, 6):  # Dic, Ene, Jul (caídas abruptas post-temporada)
        return cfg.monthly_churn_cliff
    return cfg.monthly_churn_valley  # Feb, Mar, Abr, Ago


def compute_elastic_infra_and_ai_cost(
    mau_total: float,
    paid_pro_active: float,
    paid_pro_plus_active: float,
    b2b_active: float,
    seasonal_weight: float,
) -> Dict[str, float]:
    """Calcula el COGS técnico mensual con autoscaling elástico y cuotas por plan."""
    # Factor de intensidad de uso mensual (en octubre un MAU consulta 2,4x más que en febrero)
    intensity = 0.45 + 7.5 * seasonal_weight  # ~0,56 en Feb; ~2,51 en Oct

    # 1. Suelo fijo de arquitectura elástica (Cloud Run/Fargate min, RDS Serverless, R2 800GB, CI/CD)
    base_infra_floor = 210.0

    # 2. Compute elástico API + workers Boletáculo (escala con MAU e intensidad)
    compute_elastic = 0.022 * mau_total * (0.6 + 0.4 * intensity)

    # 3. Tiles y mapas offline (Cloudflare R2 $0 egress + lectura PMTiles/COG)
    tiles_storage_r2 = 14.0 + mau_total * API_COSTS["tiles_per_active_user_r2_eur"] * intensity

    # 4. Datos meteorológicos (Open-Meteo comercial + AEMET/SAIH gratuitos en caché)
    meteo_cost = (
        API_COSTS["open_meteo_pro_mo_eur"]
        if mau_total >= 15_000
        else API_COSTS["open_meteo_standard_mo_eur"]
    )

    # 5. LLM Recolector+ (solo usuarios de pago + B2B; Explorer no accede a LLM)
    # Uso medio realista por usuario de pago activo (ponderado por intensidad estacional):
    # Pro: ~3,2 consultas/mes medio anual (~7,5 en Oct, ~1,8 en Feb)
    # Pro+: ~14,0 consultas/mes medio anual (~32 en Oct, ~7 en Feb)
    # B2B: ~12,0 consultas/mes
    llm_queries_pro = paid_pro_active * 3.0 * intensity
    llm_queries_pro_plus = paid_pro_plus_active * 13.0 * intensity
    llm_queries_b2b = b2b_active * 10.0 * intensity
    llm_queries_total = llm_queries_pro + llm_queries_pro_plus + llm_queries_b2b
    llm_cost = llm_queries_total * API_COSTS["llm_query_router_eur"]

    # 6. Boletáculo Vision CV (incluye freemium básico limitado 5 fotos/mes en Explorer)
    free_mau = max(mau_total - (paid_pro_active + paid_pro_plus_active), 0.0)
    cv_photos_free = free_mau * 0.9 * intensity       # ~2,2 fotos en Oct por MAU gratis
    cv_photos_pro = paid_pro_active * 3.5 * intensity  # ~8,8 fotos en Oct por Pro
    cv_photos_pro_plus = paid_pro_plus_active * 12.0 * intensity
    cv_photos_total = cv_photos_free + cv_photos_pro + cv_photos_pro_plus
    cv_cost = cv_photos_total * API_COSTS["cv_photo_serverless_l4_eur"]

    # 7. Soporte variable, notificaciones push, SMS/email transaccional y DB privada
    support_and_db_var = 0.008 * mau_total + 0.06 * (paid_pro_active + paid_pro_plus_active) + 1.2 * b2b_active

    total = (
        base_infra_floor
        + compute_elastic
        + tiles_storage_r2
        + meteo_cost
        + llm_cost
        + cv_cost
        + support_and_db_var
    )

    return {
        "base_infra_floor_eur": round(base_infra_floor, 2),
        "compute_elastic_eur": round(compute_elastic, 2),
        "tiles_r2_eur": round(tiles_storage_r2, 2),
        "meteo_eur": round(meteo_cost, 2),
        "llm_recolector_eur": round(llm_cost, 2),
        "vision_cv_eur": round(cv_cost, 2),
        "support_db_var_eur": round(support_and_db_var, 2),
        "total_cogs_eur": round(total, 2),
        "llm_queries": int(round(llm_queries_total)),
        "cv_photos": int(round(cv_photos_total)),
    }


def compute_plan_unit_economics(cfg: ScenarioConfig) -> Dict[str, Any]:
    """Calcula métricas unitarias exactas por plan y agregadas (blended)."""
    net_pro_m = net_b2c_revenue(cfg.pro_monthly_pvp)
    net_pro_a = net_b2c_revenue(cfg.pro_annual_pvp)
    net_pp_m = net_b2c_revenue(cfg.pro_plus_monthly_pvp)
    net_pp_a = net_b2c_revenue(cfg.pro_plus_annual_pvp)

    # Vida media esperada de un suscriptor mensual adquirido ponderada por los meses de alta estacional.
    # Simulamos una cohorte de 1.000 usuarios mensuales entrando según SEASONAL_DEMAND_WEIGHTS.
    expected_months_monthly = 0.0
    for start_m, w in enumerate(SEASONAL_DEMAND_WEIGHTS):
        alive = 1.0
        months_lived = 0.0
        for step in range(24):
            months_lived += alive
            ch = get_monthly_churn((start_m + step) % 12, cfg)
            alive *= (1.0 - ch)
            if alive < 1e-4:
                break
        expected_months_monthly += w * months_lived

    # Vida media de un suscriptor anual (en años) con renovación anual constante
    expected_years_annual = 1.0 / (1.0 - cfg.annual_renewal_rate)

    # COGS variable anual estimado por suscriptor de pago (media anual ponderada)
    # Pro: ~36 consultas LLM/año (0,28 EUR) + ~42 fotos CV/año (0,05 EUR) + compute/DB/tiles/soporte (~1,55 EUR) = ~1,88 EUR/año
    # Pro+: ~156 consultas LLM/año (1,22 EUR) + ~144 fotos CV/año (0,17 EUR) + LiDAR tiles/compute/soporte (~3,20 EUR) = ~4,59 EUR/año
    cogs_pro_annual = 1.88
    cogs_pro_plus_annual = 4.59
    cogs_pro_monthly = 0.24  # mayor intensidad durante los pocos meses activos
    cogs_pro_plus_monthly = 0.58

    # Si se usa Pase Temporada 90d en lugar de mensual puro
    if cfg.season_pass_90d_pvp > 0.0:
        net_short_pro = net_b2c_revenue(cfg.season_pass_90d_pvp)
        net_short_pp = net_b2c_revenue(cfg.season_pass_90d_pvp * 1.85)
        # Recompra en siguiente temporada de un pase 90d (~35 % de renovación anual)
        short_repeat_years = 1.0 / (1.0 - 0.35)
        ltv_pro_short = (net_short_pro - 0.85) * short_repeat_years
        ltv_pp_short = (net_short_pp - 1.90) * short_repeat_years
        gm_pro_short_pct = (net_short_pro - 0.85) / net_short_pro * 100.0
        gm_pp_short_pct = (net_short_pp - 1.90) / net_short_pp * 100.0
        arpu_short_pro_yr = net_short_pro
        arpu_short_pp_yr = net_short_pp
    else:
        ltv_pro_short = (net_pro_m - cogs_pro_monthly) * expected_months_monthly
        ltv_pp_short = (net_pp_m - cogs_pro_plus_monthly) * expected_months_monthly
        gm_pro_short_pct = (net_pro_m - cogs_pro_monthly) / net_pro_m * 100.0
        gm_pp_short_pct = (net_pp_m - cogs_pro_plus_monthly) / net_pp_m * 100.0
        arpu_short_pro_yr = net_pro_m * expected_months_monthly
        arpu_short_pp_yr = net_pp_m * expected_months_monthly

    gm_pro_a_pct = (net_pro_a - cogs_pro_annual) / net_pro_a * 100.0
    gm_pp_a_pct = (net_pp_a - cogs_pro_plus_annual) / net_pp_a * 100.0
    ltv_pro_a = (net_pro_a - cogs_pro_annual) * expected_years_annual
    ltv_pp_a = (net_pp_a - cogs_pro_plus_annual) * expected_years_annual

    w_a = cfg.annual_plan_share
    w_s = 1.0 - w_a
    w_pp = cfg.pro_plus_share
    w_p = 1.0 - w_pp

    blended_first_year_net_arpu = (
        w_a * (w_p * net_pro_a + w_pp * net_pp_a)
        + w_s * (w_p * arpu_short_pro_yr + w_pp * arpu_short_pp_yr)
    )
    blended_ltv = (
        w_a * (w_p * ltv_pro_a + w_pp * ltv_pp_a)
        + w_s * (w_p * ltv_pro_short + w_pp * ltv_pp_short)
    )
    blended_gm_pct = (
        w_a * (w_p * gm_pro_a_pct + w_pp * gm_pp_a_pct)
        + w_s * (w_p * gm_pro_short_pct + w_pp * gm_pp_short_pct)
    )

    ltv_cac_blended = blended_ltv / cfg.cac_blended_b2c_eur
    ltv_cac_pro_short = ltv_pro_short / cfg.cac_blended_b2c_eur
    ltv_cac_pro_annual = ltv_pro_a / cfg.cac_blended_b2c_eur

    # Payback en meses sobre margen bruto mensualizado (devengado) y sobre caja inicial (cash)
    monthly_gross_margin_blended = (blended_first_year_net_arpu * (blended_gm_pct / 100.0)) / 12.0
    payback_accrual_months = cfg.cac_blended_b2c_eur / monthly_gross_margin_blended
    # Cash payback: en planes anuales el cobro es mes 0 -> payback de caja inmediato si neto > CAC
    cash_month0_blended = (
        w_a * (w_p * net_pro_a + w_pp * net_pp_a)
        + w_s * (w_p * (net_b2c_revenue(cfg.season_pass_90d_pvp) if cfg.season_pass_90d_pvp > 0 else net_pro_m)
                 + w_pp * (net_b2c_revenue(cfg.season_pass_90d_pvp * 1.85) if cfg.season_pass_90d_pvp > 0 else net_pp_m))
    )
    cash_payback_immediate = cash_month0_blended >= cfg.cac_blended_b2c_eur

    # Break-even en suscriptores equivalentes anuales (blended B2C) para cubrir:
    # 1) Infraestructura fija base (~250 EUR/mes = 3.000 EUR/año)
    # 2) OpEx completo Año 2 (sin contar B2B)
    # 3) OpEx completo Año 3 (sin contar B2B)
    net_margin_per_b2c_sub_yr = blended_first_year_net_arpu * (blended_gm_pct / 100.0)
    be_subs_infra = math.ceil((250.0 * 12.0) / net_margin_per_b2c_sub_yr)
    be_subs_opex_y1 = math.ceil((cfg.fixed_opex_monthly[0] * 12.0) / net_margin_per_b2c_sub_yr)
    be_subs_opex_y2 = math.ceil((cfg.fixed_opex_monthly[1] * 12.0) / net_margin_per_b2c_sub_yr)
    be_subs_opex_y3 = math.ceil((cfg.fixed_opex_monthly[2] * 12.0) / net_margin_per_b2c_sub_yr)

    # B2B unit economics (blended 80% hostelería/turismo + 20% cotos)
    b2b_net_arpu_yr = (0.80 * PRICING_CURRENT["b2b_hospitality_annual_net"] + 0.20 * PRICING_CURRENT["b2b_coto_annual_net"]) * (1.0 - PAYMENT_FEE_B2B)
    b2b_cogs_yr = 28.0
    b2b_gm_pct = (b2b_net_arpu_yr - b2b_cogs_yr) / b2b_net_arpu_yr * 100.0
    b2b_renewal = 0.72
    b2b_ltv = (b2b_net_arpu_yr - b2b_cogs_yr) / (1.0 - b2b_renewal)
    b2b_ltv_cac = b2b_ltv / cfg.cac_b2b_eur

    return {
        "pro_monthly_net_eur": round(net_pro_m, 2),
        "pro_annual_net_eur": round(net_pro_a, 2),
        "pro_annual_net_monthly_equiv_eur": round(net_pro_a / 12.0, 2),
        "pro_plus_monthly_net_eur": round(net_pp_m, 2),
        "pro_plus_annual_net_eur": round(net_pp_a, 2),
        "pro_plus_annual_net_monthly_equiv_eur": round(net_pp_a / 12.0, 2),
        "expected_monthly_sub_lifespan_months": round(expected_months_monthly, 2),
        "expected_annual_sub_lifespan_years": round(expected_years_annual, 2),
        "blended_b2c_arpu_annualized_net_eur": round(blended_first_year_net_arpu, 2),
        "blended_b2c_arpu_monthly_equiv_eur": round(blended_first_year_net_arpu / 12.0, 2),
        "gross_margin_pct_by_plan": {
            "pro_short_or_monthly": round(gm_pro_short_pct, 1),
            "pro_annual": round(gm_pro_a_pct, 1),
            "pro_plus_short_or_monthly": round(gm_pp_short_pct, 1),
            "pro_plus_annual": round(gm_pp_a_pct, 1),
            "blended_b2c": round(blended_gm_pct, 1),
            "b2b_blended": round(b2b_gm_pct, 1),
        },
        "ltv_eur": {
            "pro_short_or_monthly": round(ltv_pro_short, 2),
            "pro_annual": round(ltv_pro_a, 2),
            "pro_plus_short_or_monthly": round(ltv_pp_short, 2),
            "pro_plus_annual": round(ltv_pp_a, 2),
            "blended_b2c": round(blended_ltv, 2),
            "b2b_blended": round(b2b_ltv, 2),
        },
        "cac_eur": {
            "blended_b2c": cfg.cac_blended_b2c_eur,
            "b2b": cfg.cac_b2b_eur,
        },
        "ltv_cac_ratio": {
            "pro_short_or_monthly": round(ltv_cac_pro_short, 2),
            "pro_annual": round(ltv_cac_pro_annual, 2),
            "blended_b2c": round(ltv_cac_blended, 2),
            "b2b_blended": round(b2b_ltv_cac, 2),
        },
        "payback_accrual_months_b2c": round(payback_accrual_months, 1),
        "cash_month0_collected_b2c_eur": round(cash_month0_blended, 2),
        "cash_payback_immediate_month0": cash_payback_immediate,
        "breakeven_b2c_subs_equivalent": {
            "infra_floor_only": be_subs_infra,
            "full_opex_y1_b2c_only": be_subs_opex_y1,
            "full_opex_y2_b2c_only": be_subs_opex_y2,
            "full_opex_y3_b2c_only": be_subs_opex_y3,
        },
    }


def run_scenario_36m(cfg: ScenarioConfig) -> Dict[str, Any]:
    """Simula 36 meses (3 años completos) con cohortes estacionales, devengo y caja."""
    net_pro_m = net_b2c_revenue(cfg.pro_monthly_pvp)
    net_pro_a = net_b2c_revenue(cfg.pro_annual_pvp)
    net_pp_m = net_b2c_revenue(cfg.pro_plus_monthly_pvp)
    net_pp_a = net_b2c_revenue(cfg.pro_plus_annual_pvp)

    use_season_pass = cfg.season_pass_90d_pvp > 0.0
    net_sp_pro = net_b2c_revenue(cfg.season_pass_90d_pvp) if use_season_pass else 0.0
    net_sp_pp = net_b2c_revenue(cfg.season_pass_90d_pvp * 1.85) if use_season_pass else 0.0

    # Estado acumulado
    cum_registered = 0.0
    pro_monthly_pool = 0.0
    pp_monthly_pool = 0.0

    # Cohortes activas anuales: lista de dicts {start_m, pro_count, pp_count}
    annual_cohorts: List[Dict[str, float]] = []
    # Cohortes pase temporada 90 días (si aplica): duran 3 meses y renuevan 35 % a los 12 meses
    season_pass_cohorts: List[Dict[str, float]] = []

    b2b_hosp_active = 0.0
    b2b_coto_active = 0.0

    cumulative_cash = 0.0
    min_cumulative_cash = 0.0
    min_cash_month = 1
    first_ebitda_pos_month = None
    first_cash_pos_month = None
    infra_be_month = None

    monthly_rows: List[Dict[str, Any]] = []

    # Rampa B2B mensual (ponderada por estacionalidad para reflejar contratación pre-temporada)
    b2b_hosp_targets = [0] + cfg.b2b_hospitality_end_year
    b2b_coto_targets = [0] + cfg.b2b_cotos_end_year

    for m in range(1, 37):
        year_idx = (m - 1) // 12  # 0, 1, 2
        cal_m = (m - 1) % 12      # 0=Ene .. 11=Dic
        w_season = SEASONAL_DEMAND_WEIGHTS[cal_m]

        # Posible shock de sequía otoñal en Año 2 (Sep-Nov)
        demand_mult = 1.0
        if year_idx == 1 and cal_m in (8, 9, 10):
            demand_mult = cfg.drought_year2_autumn_factor

        # 1. Nuevos usuarios registrados y conversión B2C
        new_reg = cfg.annual_new_registrations[year_idx] * w_season * demand_mult
        cum_registered += new_reg
        mau_total = cum_registered * SEASONAL_ACTIVATION_RATE[cal_m] * (0.75 + 0.25 * demand_mult)

        new_paid_b2c = new_reg * cfg.paid_conversion_rate[year_idx]
        new_annual = new_paid_b2c * cfg.annual_plan_share
        new_short = new_paid_b2c * (1.0 - cfg.annual_plan_share)

        new_pro_annual = new_annual * (1.0 - cfg.pro_plus_share)
        new_pp_annual = new_annual * cfg.pro_plus_share
        new_pro_short = new_short * (1.0 - cfg.pro_plus_share)
        new_pp_short = new_short * cfg.pro_plus_share

        # 2. Renovaciones anuales de cohortes creadas hace 12 o 24 meses
        renewed_pro_annual = 0.0
        renewed_pp_annual = 0.0
        for coh in annual_cohorts:
            age = m - int(coh["start_m"])
            if age == 12:
                ren_rate = cfg.annual_renewal_rate * (0.85 + 0.15 * demand_mult)
                renewed_pro_annual += coh["pro_count"] * ren_rate
                renewed_pp_annual += coh["pp_count"] * ren_rate

        total_new_or_ren_pro_a = new_pro_annual + renewed_pro_annual
        total_new_or_ren_pp_a = new_pp_annual + renewed_pp_annual
        if total_new_or_ren_pro_a > 0 or total_new_or_ren_pp_a > 0:
            annual_cohorts.append({
                "start_m": m,
                "pro_count": total_new_or_ren_pro_a,
                "pp_count": total_new_or_ren_pp_a,
            })

        # Contamos anuales vigentes este mes (edad 0..11)
        active_pro_annual = sum(
            c["pro_count"] for c in annual_cohorts if 0 <= (m - int(c["start_m"])) < 12
        )
        active_pp_annual = sum(
            c["pp_count"] for c in annual_cohorts if 0 <= (m - int(c["start_m"])) < 12
        )

        # 3. Pool mensual o Pase Temporada 90d
        if use_season_pass:
            ren_sp_pro = 0.0
            ren_sp_pp = 0.0
            for sp in season_pass_cohorts:
                if (m - int(sp["start_m"])) == 12:
                    ren_sp_pro += sp["pro_count"] * 0.35 * (0.85 + 0.15 * demand_mult)
                    ren_sp_pp += sp["pp_count"] * 0.35 * (0.85 + 0.15 * demand_mult)
            tot_sp_pro = new_pro_short + ren_sp_pro
            tot_sp_pp = new_pp_short + ren_sp_pp
            if tot_sp_pro > 0 or tot_sp_pp > 0:
                season_pass_cohorts.append({
                    "start_m": m,
                    "pro_count": tot_sp_pro,
                    "pp_count": tot_sp_pp,
                })
            active_pro_short = sum(
                c["pro_count"] for c in season_pass_cohorts if 0 <= (m - int(c["start_m"])) < 3
            )
            active_pp_short = sum(
                c["pp_count"] for c in season_pass_cohorts if 0 <= (m - int(c["start_m"])) < 3
            )
            rev_short_accrual = active_pro_short * (net_sp_pro / 3.0) + active_pp_short * (net_sp_pp / 3.0)
            cash_short = tot_sp_pro * net_sp_pro + tot_sp_pp * net_sp_pp
        else:
            churn_m = get_monthly_churn(cal_m, cfg)
            pro_monthly_pool = pro_monthly_pool * (1.0 - churn_m) + new_pro_short
            pp_monthly_pool = pp_monthly_pool * (1.0 - churn_m) + new_pp_short
            active_pro_short = pro_monthly_pool
            active_pp_short = pp_monthly_pool
            rev_short_accrual = active_pro_short * net_pro_m + active_pp_short * net_pp_m
            cash_short = rev_short_accrual

        # 4. Ingresos B2C devengados vs caja cobrada
        rev_annual_accrual = active_pro_annual * (net_pro_a / 12.0) + active_pp_annual * (net_pp_a / 12.0)
        cash_annual = total_new_or_ren_pro_a * net_pro_a + total_new_or_ren_pp_a * net_pp_a

        rev_b2c_accrual = rev_annual_accrual + rev_short_accrual
        cash_b2c = cash_annual + cash_short

        # 5. B2B (Hostelería/Turismo + Cotos/Ayuntamientos) y Marketplace
        delta_hosp = (b2b_hosp_targets[year_idx + 1] - b2b_hosp_targets[year_idx]) * w_season
        delta_coto = (b2b_coto_targets[year_idx + 1] - b2b_coto_targets[year_idx]) * (1.0 / 12.0)
        b2b_hosp_active += delta_hosp
        b2b_coto_active += delta_coto
        b2b_total_active = b2b_hosp_active + b2b_coto_active

        net_hosp_mo = PRICING_CURRENT["b2b_hospitality_annual_net"] * (1.0 - PAYMENT_FEE_B2B) / 12.0
        net_coto_mo = PRICING_CURRENT["b2b_coto_annual_net"] * (1.0 - PAYMENT_FEE_B2B) / 12.0
        rev_b2b_saas = b2b_hosp_active * net_hosp_mo + b2b_coto_active * net_coto_mo
        # Caja B2B: simplificación conservadora de cobro anual al alta para cotos y mensualizado/anual para hostelería
        cash_b2b_saas = rev_b2b_saas

        # Marketplace GMV distribuido con fuerte peso estacional (90 % en primavera/otoño)
        gmv_month = cfg.marketplace_gmv_annual[year_idx] * w_season * demand_mult
        rev_marketplace = gmv_month * MARKETPLACE_NET_TAKE_RATE

        rev_total_accrual = rev_b2c_accrual + rev_b2b_saas + rev_marketplace
        cash_in_total = cash_b2c + cash_b2b_saas + rev_marketplace

        # 6. Costes variables (infra + IA + CV + tiles)
        total_pro_active = active_pro_annual + active_pro_short
        total_pp_active = active_pp_annual + active_pp_short
        total_b2c_paid_active = total_pro_active + total_pp_active

        cogs = compute_elastic_infra_and_ai_cost(
            mau_total=mau_total,
            paid_pro_active=total_pro_active,
            paid_pro_plus_active=total_pp_active,
            b2b_active=b2b_total_active,
            seasonal_weight=w_season * demand_mult,
        )

        # 7. Marketing (CAC) + OpEx fijo
        cac_spend = new_paid_b2c * cfg.cac_blended_b2c_eur + (delta_hosp + delta_coto) * cfg.cac_b2b_eur
        fixed_opex = cfg.fixed_opex_monthly[year_idx]

        gross_profit = rev_total_accrual - cogs["total_cogs_eur"]
        ebitda = gross_profit - cac_spend - fixed_opex
        cash_flow = cash_in_total - cogs["total_cogs_eur"] - cac_spend - fixed_opex
        cumulative_cash += cash_flow

        if cumulative_cash < min_cumulative_cash:
            min_cumulative_cash = cumulative_cash
            min_cash_month = m

        if infra_be_month is None and rev_total_accrual >= cogs["total_cogs_eur"]:
            infra_be_month = m
        if first_ebitda_pos_month is None and ebitda >= 0.0:
            first_ebitda_pos_month = m
        if first_cash_pos_month is None and cash_flow >= 0.0:
            first_cash_pos_month = m

        monthly_rows.append({
            "month": m,
            "year": year_idx + 1,
            "cal_month": MONTH_NAMES[cal_m],
            "seasonal_weight": round(w_season, 4),
            "new_registered": int(round(new_reg)),
            "cum_registered": int(round(cum_registered)),
            "mau_total": int(round(mau_total)),
            "new_paid_b2c": int(round(new_paid_b2c)),
            "active_paid_b2c": int(round(total_b2c_paid_active)),
            "active_b2c_annual": int(round(active_pro_annual + active_pp_annual)),
            "active_b2c_short": int(round(active_pro_short + active_pp_short)),
            "active_b2b": int(round(b2b_total_active)),
            "rev_b2c_accrual_eur": round(rev_b2c_accrual, 2),
            "rev_b2b_saas_eur": round(rev_b2b_saas, 2),
            "rev_marketplace_eur": round(rev_marketplace, 2),
            "rev_total_accrual_eur": round(rev_total_accrual, 2),
            "cash_in_total_eur": round(cash_in_total, 2),
            "cogs_total_eur": cogs["total_cogs_eur"],
            "cogs_breakdown": cogs,
            "cac_spend_eur": round(cac_spend, 2),
            "fixed_opex_eur": round(fixed_opex, 2),
            "gross_margin_pct": round((gross_profit / rev_total_accrual * 100.0) if rev_total_accrual > 0 else 0.0, 1),
            "ebitda_eur": round(ebitda, 2),
            "cash_flow_eur": round(cash_flow, 2),
            "cumulative_cash_eur": round(cumulative_cash, 2),
        })

    # Agregados anuales
    annual_summary = []
    for yr in (1, 2, 3):
        rows_yr = [r for r in monthly_rows if r["year"] == yr]
        rev_acc = sum(r["rev_total_accrual_eur"] for r in rows_yr)
        rev_b2c = sum(r["rev_b2c_accrual_eur"] for r in rows_yr)
        rev_b2b = sum(r["rev_b2b_saas_eur"] for r in rows_yr)
        rev_mkt = sum(r["rev_marketplace_eur"] for r in rows_yr)
        cash_in = sum(r["cash_in_total_eur"] for r in rows_yr)
        cogs_yr = sum(r["cogs_total_eur"] for r in rows_yr)
        cac_yr = sum(r["cac_spend_eur"] for r in rows_yr)
        opex_yr = sum(r["fixed_opex_eur"] for r in rows_yr)
        ebitda_yr = sum(r["ebitda_eur"] for r in rows_yr)
        cf_yr = sum(r["cash_flow_eur"] for r in rows_yr)
        peak_oct = next(r for r in rows_yr if r["cal_month"] == "Oct")
        valley_feb = next(r for r in rows_yr if r["cal_month"] == "Feb")

        annual_summary.append({
            "year": yr,
            "end_cum_registered": rows_yr[-1]["cum_registered"],
            "peak_oct_mau": peak_oct["mau_total"],
            "valley_feb_mau": valley_feb["mau_total"],
            "peak_oct_active_paid_b2c": peak_oct["active_paid_b2c"],
            "end_dec_active_paid_b2c": rows_yr[-1]["active_paid_b2c"],
            "end_dec_active_b2b": rows_yr[-1]["active_b2b"],
            "rev_b2c_accrual_eur": round(rev_b2c, 2),
            "rev_b2b_saas_eur": round(rev_b2b, 2),
            "rev_marketplace_eur": round(rev_mkt, 2),
            "rev_total_accrual_eur": round(rev_acc, 2),
            "cash_in_total_eur": round(cash_in, 2),
            "arr_exit_dec_eur": round(rows_yr[-1]["rev_total_accrual_eur"] * 12.0, 2),
            "cogs_total_eur": round(cogs_yr, 2),
            "gross_margin_pct": round((rev_acc - cogs_yr) / rev_acc * 100.0 if rev_acc > 0 else 0.0, 1),
            "cac_spend_eur": round(cac_yr, 2),
            "fixed_opex_eur": round(opex_yr, 2),
            "ebitda_eur": round(ebitda_yr, 2),
            "ebitda_margin_pct": round((ebitda_yr / rev_acc * 100.0) if rev_acc > 0 else 0.0, 1),
            "operating_cash_flow_eur": round(cf_yr, 2),
            "end_cumulative_cash_eur": rows_yr[-1]["cumulative_cash_eur"],
            "oct_cash_in_share_pct": round(peak_oct["cash_in_total_eur"] / cash_in * 100.0 if cash_in > 0 else 0.0, 1),
            "oct_cogs_eur": peak_oct["cogs_total_eur"],
            "feb_cogs_eur": valley_feb["cogs_total_eur"],
        })

    # Mes de break-even sostenido (primer mes a partir del cual EBITDA acumulado de los últimos 12m >= 0)
    sustained_ebitda_be_month = None
    for idx in range(11, 36):
        trailing_12m_ebitda = sum(monthly_rows[j]["ebitda_eur"] for j in range(idx - 11, idx + 1))
        if trailing_12m_ebitda >= 0.0:
            sustained_ebitda_be_month = monthly_rows[idx]["month"]
            break

    # Necesidad de caja con colchón de seguridad del 20 %
    min_funding_needed_raw = abs(min_cumulative_cash)
    recommended_seed_buffer = round(min_funding_needed_raw * 1.25, -3)  # redondeo a miles

    return {
        "config": asdict(cfg),
        "unit_economics": compute_plan_unit_economics(cfg),
        "annual_summary": annual_summary,
        "milestones": {
            "infra_breakeven_month": infra_be_month,
            "first_monthly_ebitda_positive_month": first_ebitda_pos_month,
            "first_monthly_cash_positive_month": first_cash_pos_month,
            "sustained_trailing_12m_ebitda_be_month": sustained_ebitda_be_month,
            "min_cumulative_cash_eur": round(min_cumulative_cash, 2),
            "min_cash_month": min_cash_month,
            "min_cash_cal_label": f"M{min_cash_month} ({MONTH_NAMES[(min_cash_month - 1) % 12]} A{(min_cash_month - 1) // 12 + 1})",
            "recommended_seed_with_25pct_buffer_eur": int(recommended_seed_buffer),
            "ending_cash_m36_eur": monthly_rows[-1]["cumulative_cash_eur"],
            "total_36m_revenue_accrual_eur": round(sum(r["rev_total_accrual_eur"] for r in monthly_rows), 2),
            "total_36m_cash_in_eur": round(sum(r["cash_in_total_eur"] for r in monthly_rows), 2),
            "total_36m_ebitda_eur": round(sum(r["ebitda_eur"] for r in monthly_rows), 2),
        },
        "monthly_series": monthly_rows,
    }


def audit_current_business_plan() -> Dict[str, Any]:
    """Audita cuantitativamente los supuestos de web/negocio.html y generate_business_plan.py."""
    # En generate_business_plan.py (línea 1699): mrr_total = pro_users * 7.0 + b2b_rest * (59.0 + 0.09 * 800.0)
    assumed_b2c_arpu_mo = 7.00
    assumed_b2c_arpu_yr = assumed_b2c_arpu_mo * 12.0  # 84,00 EUR/año

    # Realidad tras IVA 21 % y comisiones blended 11,25 % con precios publicados (39 EUR/año y 7,99 EUR/mes)
    real_pro_annual_net_yr = net_b2c_revenue(PRICING_CURRENT["pro_annual_pvp"])  # 28,61 EUR/año
    real_pro_annual_net_mo = real_pro_annual_net_yr / 12.0  # 2,38 EUR/mes
    real_pro_monthly_net_mo = net_b2c_revenue(PRICING_CURRENT["pro_monthly_pvp"])  # 5,86 EUR/mes
    # Si un mensual solo permanece 2,1 meses/año en un hobby hiperestacional:
    real_pro_monthly_net_yr_seasonal = real_pro_monthly_net_mo * 2.1  # 12,31 EUR/año

    # Discrepancia de COGS en el código original (línea 1700): 290 + (0.42 + 0.55) * pro_users = 0,97 EUR/Pro/mes
    # vs KPI visible en negocio.html / página 1: "~0,55 EUR/Pro/mes".
    return {
        "assumed_b2c_arpu_monthly_eur": assumed_b2c_arpu_mo,
        "assumed_b2c_arpu_annual_eur": assumed_b2c_arpu_yr,
        "real_pro_annual_net_yr_eur": round(real_pro_annual_net_yr, 2),
        "real_pro_annual_net_mo_eur": round(real_pro_annual_net_mo, 2),
        "overestimation_factor_vs_pro_annual": round(assumed_b2c_arpu_yr / real_pro_annual_net_yr, 2),
        "real_pro_monthly_net_mo_eur": round(real_pro_monthly_net_mo, 2),
        "real_pro_monthly_seasonal_yr_eur": round(real_pro_monthly_net_yr_seasonal, 2),
        "overestimation_factor_vs_seasonal_monthly": round(assumed_b2c_arpu_yr / real_pro_monthly_net_yr_seasonal, 2),
        "plan_som_y3_b2c_subs": 13_600,
        "plan_som_y3_b2b": 280,
        "plan_som_y3_arr_eur": 1_150_000,
        "implied_b2c_arr_at_actual_net_blended_eur": round(13_600 * 30.86, 0),
        "code_cogs_per_pro_eur": 0.97,
        "reported_kpi_cogs_per_pro_eur": 0.55,
        "plan_m24_team_ops_eur_mo": 17_200,
        "spain_cost_per_senior_eng_eur_mo": 6_500,
        "b2b_implied_gmv_per_restaurant_yr_eur": round(2_200_000 / 280, 0),
    }


def peak_weekend_stress_test() -> Dict[str, Any]:
    """Simula un fin de semana pico de octubre (48h: Vie 18h - Dom 18h) tras lluvias intensas."""
    tiers = [5_000, 20_000, 50_000]
    results = []

    for active_users in tiers:
        # Distribución de tráfico en 48h:
        # - Pico horario (Sáb 07:30-08:30 o Vie 21:00-22:00): 12 % de los activos del finde en 1 hora
        # - Concurrencia simultánea en el minuto pico: 2,0 % de activos
        peak_hour_users = int(active_users * 0.12)
        concurrent_users_peak = int(active_users * 0.020)

        # Carga por usuario activo durante las 48h pico:
        # - 180 peticiones de teselas vectoriales/COG (pan/zoom)
        # - 18 % descarga pack offline comarcal (55 MB promedio) -> ~9,9 MB/usuario medio
        # - 1,8 fotos analizadas con Boletáculo Vision CV (incluye freemium básico)
        # - 0,55 consultas Recolector+ LLM blended (12 % activos son de pago y hacen ~4,2 consultas; más pequeñas pruebas)
        # - 38 llamadas API (predicción, pines, geovalla cotos)
        total_tile_reqs = active_users * 180
        offline_pack_gb = active_users * 0.18 * 0.055  # GB totales descargados
        tile_transfer_gb = total_tile_reqs * 0.000035  # ~35 KB/tesela media -> GB
        total_egress_gb = offline_pack_gb + tile_transfer_gb

        total_cv_photos = int(active_users * 1.8)
        peak_cv_photos_per_min = round(total_cv_photos * 0.14 / 60.0, 1)

        total_llm_queries = int(active_users * 0.55)
        peak_llm_queries_per_min = round(total_llm_queries * 0.14 / 60.0, 1)

        total_api_reqs = active_users * 38
        peak_api_rps = round(total_api_reqs * 0.12 / 3600.0, 1)

        # --- ARQUITECTURA A: ELÁSTICA OPTIMIZADA (RECOMENDADA) ---
        # Compute autoscale (Fargate/Cloud Run): ~1 vCPU por cada 18 RPS con holgura 2x durante 18h pico + mínimo 30h
        peak_vcpus = max(4, math.ceil(peak_api_rps / 12.0) * 2)
        fargate_vcpu_hr_eur = 0.04048 * EUR_PER_USD + 0.004445 * 2 * EUR_PER_USD  # vCPU + 2GB RAM
        opt_compute_48h = (peak_vcpus * 18.0 + max(2, peak_vcpus // 4) * 30.0) * fargate_vcpu_hr_eur

        # Cloudflare R2 ($0 egress, $0,36/1M Class B reads)
        opt_tiles_48h = (total_tile_reqs / 1_000_000.0) * (0.36 * EUR_PER_USD) + 0.80  # prorrata storage 48h

        # Boletáculo Vision CV en GPU Serverless NVIDIA L4 (escalado a cero fuera de pico)
        opt_cv_48h = total_cv_photos * API_COSTS["cv_photo_serverless_l4_eur"]

        # LLM Recolector+ con router Flash-Lite/Flash
        opt_llm_48h = total_llm_queries * API_COSTS["llm_query_router_eur"]

        # DB + Meteo prorrata 48h (RDS Serverless autoscaling + Open-Meteo cacheado)
        opt_db_meteo_48h = 6.50 + 0.0005 * active_users

        opt_total_48h = opt_compute_48h + opt_tiles_48h + opt_cv_48h + opt_llm_48h + opt_db_meteo_48h

        # --- ARQUITECTURA B: NO OPTIMIZADA (NAIVE CLOUD + MAPBOX + GPU 24/7 + LLM FLAGSHIP) ---
        # EC2/ECS sobredimensionado + GPU g5.xlarge dedicada para absorber el pico (prorrata 48h de 1..4 nodos)
        gpu_nodes = 1 if active_users <= 5_000 else (2 if active_users <= 20_000 else 5)
        unopt_compute_48h = opt_compute_48h * 2.2 + gpu_nodes * 48.0 * (1.05 * EUR_PER_USD)
        # AWS CloudFront egress ($0,085/GB) + Mapbox Mobile SDK ($4/1k MAU por encima de 25k)
        mapbox_extra = max(0, active_users - 25_000) / 1000.0 * API_COSTS["mapbox_per_1k_mau_over_25k_eur"]
        unopt_tiles_48h = total_egress_gb * API_COSTS["cloudfront_egress_per_gb_eur"] + mapbox_extra
        # LLM flagship sin router ni caché
        unopt_llm_48h = total_llm_queries * API_COSTS["llm_query_flagship_unopt_eur"]
        unopt_db_meteo_48h = opt_db_meteo_48h * 2.5
        unopt_total_48h = unopt_compute_48h + unopt_tiles_48h + unopt_llm_48h + unopt_db_meteo_48h

        # Coste anualizado: si se dimensionara fijo para este pico todo el año vs autoscaling elástico
        # (10 findes pico/año + 20 findes medios + 22 findes valle)
        elastic_annual_infra_equiv = opt_total_48h * 16.5 + 210.0 * 12.0
        fixed_peak_annual_infra_equiv = (
            (peak_vcpus * fargate_vcpu_hr_eur * 730.0 + gpu_nodes * 1.05 * EUR_PER_USD * 730.0 + 350.0) * 12.0
        )

        results.append({
            "active_users_weekend": active_users,
            "peak_hour_users": peak_hour_users,
            "concurrent_users_peak": concurrent_users_peak,
            "peak_api_rps": peak_api_rps,
            "total_cv_photos": total_cv_photos,
            "peak_cv_photos_per_min": peak_cv_photos_per_min,
            "total_llm_queries": total_llm_queries,
            "peak_llm_queries_per_min": peak_llm_queries_per_min,
            "total_egress_gb": round(total_egress_gb, 1),
            "elastic_optimized_48h_eur": {
                "compute_autoscale": round(opt_compute_48h, 2),
                "tiles_r2_maplibre": round(opt_tiles_48h, 2),
                "vision_cv_l4_serverless": round(opt_cv_48h, 2),
                "llm_recolector_router": round(opt_llm_48h, 2),
                "db_and_meteo": round(opt_db_meteo_48h, 2),
                "total_48h": round(opt_total_48h, 2),
                "cost_per_active_user_eur": round(opt_total_48h / active_users, 4),
            },
            "unoptimized_naive_48h_eur": {
                "compute_and_dedicated_gpu": round(unopt_compute_48h, 2),
                "tiles_cloudfront_mapbox": round(unopt_tiles_48h, 2),
                "llm_flagship_unrouted": round(unopt_llm_48h, 2),
                "db_and_meteo": round(unopt_db_meteo_48h, 2),
                "total_48h": round(unopt_total_48h, 2),
                "cost_per_active_user_eur": round(unopt_total_48h / active_users, 4),
            },
            "savings_48h_pct": round((1.0 - opt_total_48h / unopt_total_48h) * 100.0, 1),
            "annual_infra_elastic_vs_fixed_peak_eur": {
                "elastic_annual_est": round(elastic_annual_infra_equiv, 0),
                "fixed_peak_annual_est": round(fixed_peak_annual_infra_equiv, 0),
                "annual_savings_pct": round((1.0 - elastic_annual_infra_equiv / fixed_peak_annual_infra_equiv) * 100.0, 1),
            },
        })

    return {"tiers": results}


def evaluate_freemium_vision() -> Dict[str, Any]:
    """Evalúa económicamente abrir detección básica Vision + % fiabilidad en Explorer vs pago."""
    # Escala de referencia: Año 2-3 Base (60.000 usuarios registrados nuevos/año; 45.000 MAU en Oct)
    annual_new_reg = 60_000
    avg_free_photos_per_reg_yr = 4.5  # tope 5/mes; la mayoría usa 3-6 fotos en temporada
    total_free_photos_yr = annual_new_reg * avg_free_photos_per_reg_yr  # 270.000 fotos/año

    # Ingreso neto por nuevo suscriptor B2C blended (escenario Base: ~30,86 EUR año 1, LTV ~60 EUR)
    blended_ltv_b2c = compute_plan_unit_economics(SCENARIOS["base"])["ltv_eur"]["blended_b2c"]
    base_cac = SCENARIOS["base"].cac_blended_b2c_eur

    options = []
    specs = [
        ("A_bloqueado_actual", "Vision 100 % de pago (plan actual negocio.html)", 0.060, 0.0, 1.00, 0.0),
        ("B1_freemium_l4_5mes", "Freemium básico (5 fotos/mes: especie + % fiabilidad + alerta tóxicas) en GPU L4 serverless", 0.078, API_COSTS["cv_photo_serverless_l4_eur"], 0.85, 0.0),
        ("B2_freemium_ondevice", "Freemium básico cuantizado on-device (INT8 CoreML/ONNX) + validación cloud en pago", 0.078, API_COSTS["cv_photo_on_device_eur"], 0.85, 0.0),
        ("C_ilimitado_con_llm_gratis", "Anti-patrón: Vision + explicación Recolector+ LLM ilimitados en gratis", 0.042, API_COSTS["cv_photo_serverless_l4_eur"] + API_COSTS["llm_query_router_eur"], 0.82, 3.2),
    ]

    baseline_net_contrib = None
    for key, desc, conv_rate, cost_per_scan, cac_mult, extra_scans_mult in specs:
        paid_subs = int(round(annual_new_reg * conv_rate))
        scans = int(round(total_free_photos_yr * (1.0 + extra_scans_mult))) if cost_per_scan > 0 else 0
        annual_cv_cost = round(scans * cost_per_scan, 2)
        eff_cac = round(base_cac * cac_mult, 2)
        gross_ltv_value = round(paid_subs * blended_ltv_b2c, 2)
        cac_total = round(paid_subs * eff_cac, 2)
        net_economic_contrib = round(gross_ltv_value - cac_total - annual_cv_cost, 2)
        if baseline_net_contrib is None:
            baseline_net_contrib = net_economic_contrib
        incremental_vs_a = round(net_economic_contrib - baseline_net_contrib, 2)
        roi_on_cv_cost = round(incremental_vs_a / annual_cv_cost, 1) if annual_cv_cost > 0 else None

        options.append({
            "option_id": key,
            "description": desc,
            "conversion_rate_pct": round(conv_rate * 100.0, 1),
            "new_paid_subs_yr": paid_subs,
            "free_scans_yr": scans,
            "marginal_cv_cost_yr_eur": annual_cv_cost,
            "effective_cac_eur": eff_cac,
            "ltv_created_eur": gross_ltv_value,
            "cac_spend_eur": cac_total,
            "net_contribution_eur": net_economic_contrib,
            "incremental_vs_locked_eur": incremental_vs_a,
            "roi_multiple_on_cv_cost": roi_on_cv_cost,
        })

    return {
        "reference_new_registrations_yr": annual_new_reg,
        "blended_ltv_b2c_eur": blended_ltv_b2c,
        "safety_gate_note": (
            "Boletáculo Vision v1.0 registra 98,88 % de rechazo de tóxicas (2 falsos comestibles sobre 178 muestras; "
            "safety_gate_passed=false). Abrir el nivel freemium exige superar primero el 100 % en el safety gate "
            "con calibración/abstención robusta y contratar seguro de RC."
        ),
        "options": options,
    }


def seasonal_churn_and_pricing_sensitivity() -> Dict[str, Any]:
    """Sensibilidad del escenario Base ante pricing, churn estacional y shock de sequía."""
    base_cfg = SCENARIOS["base"]
    variants = [
        ("base_actual", "Base (precios actuales: 7,99 €/mes · 39 €/año)", {}),
        (
            "pricing_anual_44_90",
            "Pricing recomendado v1: Pro 8,99 €/mes · 44,90 €/año | Pro+ 16,99 €/mes · 99 €/año (84 % anual)",
            {
                "pro_monthly_pvp": 8.99,
                "pro_annual_pvp": 44.90,
                "pro_plus_monthly_pvp": 16.99,
                "pro_plus_annual_pvp": 99.00,
                "annual_plan_share": 0.84,
            },
        ),
        (
            "pricing_pase_temporada_90d",
            "Pricing recomendado v2: Pase Temporada 90d (24,90 €) + Anual 44,90 € (sin mensual puro)",
            {
                "pro_annual_pvp": 44.90,
                "pro_plus_annual_pvp": 99.00,
                "season_pass_90d_pvp": 24.90,
                "annual_plan_share": 0.72,
            },
        ),
        (
            "stress_churn_alto",
            "Estrés churn estacional: solo 45 % anual, renovación 40 %, caída Dic-Ene 78 %",
            {
                "annual_plan_share": 0.45,
                "annual_renewal_rate": 0.40,
                "monthly_churn_cliff": 0.78,
            },
        ),
        (
            "palancas_retencion_alta",
            "Retención optimizada (cuaderno setales + alertas Sep): 85 % anual, renovación 68 %",
            {
                "annual_plan_share": 0.85,
                "annual_renewal_rate": 0.68,
            },
        ),
        (
            "shock_sequia_otono_y2",
            "Shock climático: sequía otoñal en Año 2 (-40 % demanda Sep-Nov)",
            {
                "drought_year2_autumn_factor": 0.60,
            },
        ),
    ]

    summary_rows = []
    for vid, label, overrides in variants:
        cfg_dict = asdict(base_cfg)
        cfg_dict.update(overrides)
        cfg_dict["name"] = vid
        cfg_dict["label"] = label
        sim = run_scenario_36m(ScenarioConfig(**cfg_dict))
        y3 = sim["annual_summary"][2]
        ue = sim["unit_economics"]
        ms = sim["milestones"]
        summary_rows.append({
            "variant_id": vid,
            "label": label,
            "blended_b2c_arpu_yr_eur": ue["blended_b2c_arpu_annualized_net_eur"],
            "ltv_cac_b2c": ue["ltv_cac_ratio"]["blended_b2c"],
            "y3_revenue_accrual_eur": y3["rev_total_accrual_eur"],
            "y3_cash_in_eur": y3["cash_in_total_eur"],
            "y3_arr_exit_eur": y3["arr_exit_dec_eur"],
            "y3_ebitda_eur": y3["ebitda_eur"],
            "y3_ocf_eur": y3["operating_cash_flow_eur"],
            "total_36m_ebitda_eur": ms["total_36m_ebitda_eur"],
            "min_cumulative_cash_eur": ms["min_cumulative_cash_eur"],
            "recommended_seed_eur": ms["recommended_seed_with_25pct_buffer_eur"],
            "sustained_be_month": ms["sustained_trailing_12m_ebitda_be_month"],
        })

    return {"variants": summary_rows}


def main() -> None:
    assert abs(sum(SEASONAL_DEMAND_WEIGHTS) - 1.0) < 1e-9, "Los pesos estacionales deben sumar 1.0"

    output = {
        "metadata": {
            "model_version": "1.0.0",
            "currency": "EUR",
            "horizon_months": 36,
            "vat_rate": VAT_RATE,
            "blended_fee_b2c": round(BLENDED_FEE_B2C, 4),
            "seasonal_demand_weights": dict(zip(MONTH_NAMES, SEASONAL_DEMAND_WEIGHTS)),
            "gbif_madrid_empirical_pct": dict(zip(MONTH_NAMES, GBIF_MADRID_EMPIRICAL_PCT)),
            "api_unit_costs_eur": API_COSTS,
        },
        "current_plan_audit": audit_current_business_plan(),
        "scenarios": {
            key: run_scenario_36m(cfg) for key, cfg in SCENARIOS.items()
        },
        "peak_weekend_stress_test": peak_weekend_stress_test(),
        "freemium_vision_analysis": evaluate_freemium_vision(),
        "seasonal_churn_and_pricing_sensitivity": seasonal_churn_and_pricing_sensitivity(),
    }

    out_path = Path(__file__).resolve().parent / "scenarios_summary.json"
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Resumen compacto por consola para verificación inmediata
    print(f"Generado: {out_path}")
    print("\n=== AUDITORÍA PLAN ACTUAL ===")
    aud = output["current_plan_audit"]
    print(
        f"ARPU B2C asumido: {aud['assumed_b2c_arpu_annual_eur']:.2f} EUR/año vs "
        f"Pro Anual neto real: {aud['real_pro_annual_net_yr_eur']:.2f} EUR/año "
        f"(sobrestimación {aud['overestimation_factor_vs_pro_annual']}x)"
    )

    print("\n=== RESUMEN 3 ESCENARIOS (36 MESES) ===")
    for k in ("conservador", "base", "optimista"):
        sc = output["scenarios"][k]
        ue = sc["unit_economics"]
        ms = sc["milestones"]
        y1, y2, y3 = sc["annual_summary"]
        print(
            f"[{k.upper()}] ARPU B2C neto={ue['blended_b2c_arpu_annualized_net_eur']:.2f}€/año | "
            f"LTV/CAC={ue['ltv_cac_ratio']['blended_b2c']:.2f}x | "
            f"Rev Y1/Y2/Y3={y1['rev_total_accrual_eur']:,.0f}/{y2['rev_total_accrual_eur']:,.0f}/{y3['rev_total_accrual_eur']:,.0f}€ | "
            f"EBITDA Y1/Y2/Y3={y1['ebitda_eur']:,.0f}/{y2['ebitda_eur']:,.0f}/{y3['ebitda_eur']:,.0f}€ | "
            f"MinCash={ms['min_cumulative_cash_eur']:,.0f}€ ({ms['min_cash_cal_label']}) | "
            f"BE sostenido=M{ms['sustained_trailing_12m_ebitda_be_month']}"
        )

    print("\n=== SENSIBILIDAD PRICING & CHURN (SOBRE BASE) ===")
    for v in output["seasonal_churn_and_pricing_sensitivity"]["variants"]:
        print(
            f"- {v['variant_id']}: ARPU={v['blended_b2c_arpu_yr_eur']:.2f}€ | "
            f"LTV/CAC={v['ltv_cac_b2c']:.2f}x | Y3 Rev={v['y3_revenue_accrual_eur']:,.0f}€ | "
            f"Y3 EBITDA={v['y3_ebitda_eur']:,.0f}€ | MinCash={v['min_cumulative_cash_eur']:,.0f}€ | "
            f"BE=M{v['sustained_be_month']}"
        )

    print("\n=== ESTRÉS FIN DE SEMANA PICO OCTUBRE (48H) ===")
    for t in output["peak_weekend_stress_test"]["tiers"]:
        print(
            f"- {t['active_users_weekend']:,} activos: Elástico={t['elastic_optimized_48h_eur']['total_48h']:.2f}€ "
            f"({t['elastic_optimized_48h_eur']['cost_per_active_user_eur']:.4f}€/usr) vs "
            f"Naive={t['unoptimized_naive_48h_eur']['total_48h']:.2f}€ "
            f"(ahorro {t['savings_48h_pct']} %)"
        )


if __name__ == "__main__":
    main()
