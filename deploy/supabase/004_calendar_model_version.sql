-- =============================================================================
-- Boletaria — 004_calendar_model_version.sql (idempotente; ejecutar después de 003)
-- =============================================================================
-- Añade `model_version` a `public.calendar_forecast_history` para aislar el
-- histórico de evolución del calendario cuando cambia el modelo, la temporada
-- o la calibración de heladas (evitando saltos artificiales entre versiones).
-- =============================================================================

ALTER TABLE public.calendar_forecast_history
    ADD COLUMN IF NOT EXISTS model_version text NOT NULL DEFAULT 'legacy';

CREATE INDEX IF NOT EXISTS idx_cal_fc_hist_mv_lookup
    ON public.calendar_forecast_history (zone_id, species, model_version, target_date, issued_date);

-- Mantener RLS y permisos estrictamente para service_role
ALTER TABLE public.calendar_forecast_history ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.calendar_forecast_history
    FROM PUBLIC, anon, authenticated;

GRANT USAGE ON SCHEMA public TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON public.calendar_forecast_history
    TO service_role;

-- Avisar a PostgREST para que recargue el esquema con la nueva columna al instante.
NOTIFY pgrst, 'reload schema';
