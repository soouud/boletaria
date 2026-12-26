-- =============================================================================
-- Boletaria — 003_weather_history.sql (idempotente; ejecutar después de 002)
-- =============================================================================
-- Persistencia en Postgres de observaciones meteorológicas diarias, instantáneas
-- de previsión, histórico diario de evolución del calendario (gráfica de deriva)
-- y registros internos del modelo congelado en sombra.
--
-- Permite que el Cloud Run Job diario (`scripts/sync_weather_store.py`) alimente
-- todas las réplicas de Cloud Run sin depender del disco efímero del contenedor.
-- =============================================================================

-- 1. Observaciones diarias consolidadas (< hoy) y previsiones recientes (>= hoy) por comarca
CREATE TABLE IF NOT EXISTS public.daily_weather (
    zone_id text NOT NULL,
    date_iso text NOT NULL,
    precip_mm double precision NOT NULL,
    temp_2m_c double precision NOT NULL,
    temp_min_c double precision,
    soil_temp_c double precision NOT NULL,
    soil_moisture double precision NOT NULL,
    wind_kmh double precision NOT NULL,
    et0_mm double precision NOT NULL,
    ref_elevation_m double precision NOT NULL,
    source text NOT NULL,
    is_observed integer NOT NULL DEFAULT 0,
    updated_at text NOT NULL,
    PRIMARY KEY (zone_id, date_iso)
);

CREATE INDEX IF NOT EXISTS idx_daily_weather_zone_date
    ON public.daily_weather (zone_id, date_iso);

CREATE INDEX IF NOT EXISTS idx_daily_weather_zone_obs
    ON public.daily_weather (zone_id, is_observed, date_iso);

-- 2. Instantáneas diarias de previsión meteorológica (+0..+16 d) para auditoría de error
CREATE TABLE IF NOT EXISTS public.forecast_snapshots (
    zone_id text NOT NULL,
    issued_date text NOT NULL,
    target_date text NOT NULL,
    lead_days integer NOT NULL,
    precip_mm double precision NOT NULL,
    temp_2m_c double precision NOT NULL,
    temp_min_c double precision,
    soil_temp_c double precision NOT NULL,
    soil_moisture double precision NOT NULL,
    wind_kmh double precision NOT NULL,
    et0_mm double precision NOT NULL,
    ref_elevation_m double precision NOT NULL,
    source text NOT NULL,
    PRIMARY KEY (zone_id, issued_date, target_date)
);

CREATE INDEX IF NOT EXISTS idx_forecast_snapshots_zone_issued
    ON public.forecast_snapshots (zone_id, issued_date);

CREATE INDEX IF NOT EXISTS idx_forecast_snapshots_zone_lead
    ON public.forecast_snapshots (zone_id, lead_days, issued_date);

-- 3. Histórico diario de evolución del calendario (+0..+10 d) — gráfica de deriva en /cuenta
CREATE TABLE IF NOT EXISTS public.calendar_forecast_history (
    zone_id text NOT NULL,
    species text NOT NULL,
    issued_date text NOT NULL,
    target_date text NOT NULL,
    suitability_pct double precision NOT NULL,
    uncertainty_pct double precision,
    confidence_level text,
    updated_at text NOT NULL,
    PRIMARY KEY (zone_id, species, issued_date, target_date)
);

CREATE INDEX IF NOT EXISTS idx_cal_fc_hist_lookup
    ON public.calendar_forecast_history (zone_id, species, target_date, issued_date);

CREATE INDEX IF NOT EXISTS idx_cal_fc_hist_zone_issued
    ON public.calendar_forecast_history (zone_id, issued_date);

-- 4. Modelo congelado en sombra (model/shadow.py). Solo uso interno del servidor.
CREATE TABLE IF NOT EXISTS public.shadow_predictions (
    zone_id text NOT NULL,
    species text NOT NULL,
    issued_date text NOT NULL,
    target_date text NOT NULL,
    model_version text NOT NULL,
    score double precision NOT NULL,
    better_than_pct double precision NOT NULL,
    app_pct double precision,
    updated_at text NOT NULL,
    PRIMARY KEY (zone_id, species, issued_date, target_date, model_version)
);

CREATE INDEX IF NOT EXISTS idx_shadow_predictions_zone_issued
    ON public.shadow_predictions (zone_id, issued_date);

-- 5. RLS sin políticas públicas: solo el servidor (service_role) puede leer y escribir.
ALTER TABLE public.daily_weather ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.forecast_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.calendar_forecast_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shadow_predictions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.daily_weather, public.forecast_snapshots, public.calendar_forecast_history, public.shadow_predictions
    FROM PUBLIC, anon, authenticated;

GRANT USAGE ON SCHEMA public TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON public.daily_weather, public.forecast_snapshots, public.calendar_forecast_history, public.shadow_predictions
    TO service_role;

-- Avisar a PostgREST para que recargue las tablas nuevas al instante.
NOTIFY pgrst, 'reload schema';
