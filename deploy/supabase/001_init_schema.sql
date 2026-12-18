-- =============================================================================
-- Boletaria / Boletus Madrid — Supabase PostgreSQL Multi-User Schema & RLS
-- Migration: 001_init_schema.sql (idempotent, hardened for Supabase Advisors)
-- =============================================================================
-- Todas las tablas en `public` tienen RLS activado con políticas explícitas
-- `TO authenticated` y `(select auth.uid())` para evitar re-evaluación por fila.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- -----------------------------------------------------------------------------
-- Helper: actualización automática de `updated_at` (search_path fijo)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    NEW.updated_at = timezone('utc', now());
    RETURN NEW;
END;
$$;

-- =============================================================================
-- 1. profiles (1:1 con auth.users)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.profiles (
    id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email text,
    name text NOT NULL DEFAULT '',
    avatar_id text NOT NULL DEFAULT 'avatar_01_explorador',
    plan text NOT NULL DEFAULT 'Beta · Recolector+',
    favorite_zone text NOT NULL DEFAULT 'guadarrama_lozoya',
    favorite_species text NOT NULL DEFAULT 'edulis',
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

DROP TRIGGER IF EXISTS trg_profiles_updated_at ON public.profiles;
CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- Auto-creación de perfil al registrarse un usuario en Supabase Auth
-- Revocamos EXECUTE a PUBLIC/anon/authenticated para que no sea invocable vía RPC.
CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.profiles (id, email, name)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data ->> 'name', NEW.raw_user_meta_data ->> 'full_name', '')
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

REVOKE ALL ON FUNCTION public.handle_new_auth_user() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_new_auth_user();

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS profiles_select_own ON public.profiles;
CREATE POLICY profiles_select_own ON public.profiles
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = id);

DROP POLICY IF EXISTS profiles_insert_own ON public.profiles;
CREATE POLICY profiles_insert_own ON public.profiles
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = id);

DROP POLICY IF EXISTS profiles_update_own ON public.profiles;
CREATE POLICY profiles_update_own ON public.profiles
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = id)
    WITH CHECK ((select auth.uid()) = id);

DROP POLICY IF EXISTS profiles_delete_own ON public.profiles;
CREATE POLICY profiles_delete_own ON public.profiles
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = id);

-- =============================================================================
-- 2. custom_zones (zonas favoritas personalizadas del usuario)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.custom_zones (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    name text NOT NULL,
    base_zone_id text NOT NULL,
    center_lon double precision NOT NULL,
    center_lat double precision NOT NULL,
    radius_km double precision NOT NULL DEFAULT 3.0 CHECK (radius_km > 0 AND radius_km <= 50),
    shape text NOT NULL DEFAULT 'circle' CHECK (shape IN ('circle', 'polygon')),
    polygon_json jsonb,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_custom_zones_user_id ON public.custom_zones (user_id, created_at DESC);

ALTER TABLE public.custom_zones ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS custom_zones_select_own ON public.custom_zones;
CREATE POLICY custom_zones_select_own ON public.custom_zones
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS custom_zones_insert_own ON public.custom_zones;
CREATE POLICY custom_zones_insert_own ON public.custom_zones
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS custom_zones_update_own ON public.custom_zones;
CREATE POLICY custom_zones_update_own ON public.custom_zones
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS custom_zones_delete_own ON public.custom_zones;
CREATE POLICY custom_zones_delete_own ON public.custom_zones
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = user_id);

-- =============================================================================
-- 3. permits (permisos micológicos y documentación en Storage privado)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.permits (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    coto_name text NOT NULL,
    municipality text NOT NULL DEFAULT '',
    holder_name text NOT NULL DEFAULT '',
    code text NOT NULL DEFAULT '',
    valid_from date,
    valid_to date,
    daily_quota_kg numeric(6, 2),
    notes text NOT NULL DEFAULT '',
    document_storage_path text,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_permits_user_id ON public.permits (user_id, valid_to DESC);

ALTER TABLE public.permits ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS permits_select_own ON public.permits;
CREATE POLICY permits_select_own ON public.permits
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS permits_insert_own ON public.permits;
CREATE POLICY permits_insert_own ON public.permits
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS permits_update_own ON public.permits;
CREATE POLICY permits_update_own ON public.permits
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS permits_delete_own ON public.permits;
CREATE POLICY permits_delete_own ON public.permits
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = user_id);

-- =============================================================================
-- 4. findings (Boletáculo Privado: setales y hallazgos privados)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.findings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    species text NOT NULL,
    found boolean NOT NULL DEFAULT true,
    lon double precision NOT NULL,
    lat double precision NOT NULL,
    finding_date date NOT NULL,
    notes text NOT NULL DEFAULT '',
    kg numeric(6, 2) NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_findings_user_date ON public.findings (user_id, finding_date DESC);
CREATE INDEX IF NOT EXISTS idx_findings_user_species ON public.findings (user_id, species);

ALTER TABLE public.findings ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS findings_select_own ON public.findings;
CREATE POLICY findings_select_own ON public.findings
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS findings_insert_own ON public.findings;
CREATE POLICY findings_insert_own ON public.findings
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS findings_update_own ON public.findings;
CREATE POLICY findings_update_own ON public.findings
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS findings_delete_own ON public.findings;
CREATE POLICY findings_delete_own ON public.findings
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = user_id);

-- =============================================================================
-- 5. vision_images (auditoría de escaneos Recolector+ Vision)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.vision_images (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    storage_path text NOT NULL,
    model_name text NOT NULL DEFAULT '',
    model_version text NOT NULL DEFAULT '',
    top_candidates_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    reliability_pct numeric(5, 2),
    safety_alert boolean NOT NULL DEFAULT false,
    training_consent boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_vision_images_user_created ON public.vision_images (user_id, created_at DESC);

ALTER TABLE public.vision_images ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS vision_images_select_own ON public.vision_images;
CREATE POLICY vision_images_select_own ON public.vision_images
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS vision_images_insert_own ON public.vision_images;
CREATE POLICY vision_images_insert_own ON public.vision_images
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS vision_images_update_own ON public.vision_images;
CREATE POLICY vision_images_update_own ON public.vision_images
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS vision_images_delete_own ON public.vision_images;
CREATE POLICY vision_images_delete_own ON public.vision_images
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = user_id);

-- =============================================================================
-- 6. recolector_usage (cuotas mensuales de consultas IA y Vision)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.recolector_usage (
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    year_month text NOT NULL CHECK (year_month ~ '^[0-9]{4}-[0-9]{2}$'),
    queries_used integer NOT NULL DEFAULT 0 CHECK (queries_used >= 0),
    vision_scans_used integer NOT NULL DEFAULT 0 CHECK (vision_scans_used >= 0),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    PRIMARY KEY (user_id, year_month)
);

DROP TRIGGER IF EXISTS trg_recolector_usage_updated_at ON public.recolector_usage;
CREATE TRIGGER trg_recolector_usage_updated_at
    BEFORE UPDATE ON public.recolector_usage
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.recolector_usage ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS recolector_usage_select_own ON public.recolector_usage;
CREATE POLICY recolector_usage_select_own ON public.recolector_usage
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS recolector_usage_insert_own ON public.recolector_usage;
CREATE POLICY recolector_usage_insert_own ON public.recolector_usage
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS recolector_usage_update_own ON public.recolector_usage;
CREATE POLICY recolector_usage_update_own ON public.recolector_usage
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS recolector_usage_delete_own ON public.recolector_usage;
CREATE POLICY recolector_usage_delete_own ON public.recolector_usage
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = user_id);

-- =============================================================================
-- 7. push_tokens (Expo Push Tokens por dispositivo y preferencias de alerta)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.push_tokens (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    token text NOT NULL,
    platform text NOT NULL DEFAULT 'ios' CHECK (platform IN ('ios', 'android', 'web')),
    prefs_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    UNIQUE (user_id, token)
);

CREATE INDEX IF NOT EXISTS idx_push_tokens_user_id ON public.push_tokens (user_id);

DROP TRIGGER IF EXISTS trg_push_tokens_updated_at ON public.push_tokens;
CREATE TRIGGER trg_push_tokens_updated_at
    BEFORE UPDATE ON public.push_tokens
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.push_tokens ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS push_tokens_select_own ON public.push_tokens;
CREATE POLICY push_tokens_select_own ON public.push_tokens
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS push_tokens_insert_own ON public.push_tokens;
CREATE POLICY push_tokens_insert_own ON public.push_tokens
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS push_tokens_update_own ON public.push_tokens;
CREATE POLICY push_tokens_update_own ON public.push_tokens
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS push_tokens_delete_own ON public.push_tokens;
CREATE POLICY push_tokens_delete_own ON public.push_tokens
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = user_id);

-- =============================================================================
-- 8. calendar_watches (días vigilados en Calendario para alertas de brotación)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.calendar_watches (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    watch_date date NOT NULL,
    zone_id text NOT NULL,
    species text NOT NULL DEFAULT 'edulis',
    label text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    UNIQUE (user_id, watch_date, zone_id, species)
);

CREATE INDEX IF NOT EXISTS idx_calendar_watches_date ON public.calendar_watches (watch_date, zone_id);
CREATE INDEX IF NOT EXISTS idx_calendar_watches_user_id ON public.calendar_watches (user_id, watch_date);

ALTER TABLE public.calendar_watches ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS calendar_watches_select_own ON public.calendar_watches;
CREATE POLICY calendar_watches_select_own ON public.calendar_watches
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS calendar_watches_insert_own ON public.calendar_watches;
CREATE POLICY calendar_watches_insert_own ON public.calendar_watches
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS calendar_watches_update_own ON public.calendar_watches;
CREATE POLICY calendar_watches_update_own ON public.calendar_watches
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS calendar_watches_delete_own ON public.calendar_watches;
CREATE POLICY calendar_watches_delete_own ON public.calendar_watches
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = user_id);

-- =============================================================================
-- 9. contact_messages (mensajes de soporte / feedback)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.contact_messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    name text NOT NULL DEFAULT '',
    email text NOT NULL DEFAULT '',
    topic text NOT NULL DEFAULT 'general',
    subject text NOT NULL DEFAULT '',
    message text NOT NULL,
    metadata_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_contact_messages_user_id ON public.contact_messages (user_id, created_at DESC);

ALTER TABLE public.contact_messages ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS contact_messages_select_own ON public.contact_messages;
CREATE POLICY contact_messages_select_own ON public.contact_messages
    FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS contact_messages_insert_own ON public.contact_messages;
CREATE POLICY contact_messages_insert_own ON public.contact_messages
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS contact_messages_update_own ON public.contact_messages;
CREATE POLICY contact_messages_update_own ON public.contact_messages
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

DROP POLICY IF EXISTS contact_messages_delete_own ON public.contact_messages;
CREATE POLICY contact_messages_delete_own ON public.contact_messages
    FOR DELETE
    TO authenticated
    USING ((select auth.uid()) = user_id);

-- =============================================================================
-- 10. Supabase Storage — Buckets privados (`vision-images` y `permit-docs`)
-- =============================================================================
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    ('vision-images', 'vision-images', false, 10485760, ARRAY['image/jpeg', 'image/png', 'image/webp']),
    ('permit-docs',   'permit-docs',   false, 10485760, ARRAY['application/pdf', 'image/jpeg', 'image/png', 'image/webp'])
ON CONFLICT (id) DO NOTHING;

DROP POLICY IF EXISTS storage_private_select_own ON storage.objects;
CREATE POLICY storage_private_select_own ON storage.objects
    FOR SELECT
    TO authenticated
    USING (
        bucket_id IN ('vision-images', 'permit-docs')
        AND (select auth.uid())::text = (storage.foldername(name))[1]
    );

DROP POLICY IF EXISTS storage_private_insert_own ON storage.objects;
CREATE POLICY storage_private_insert_own ON storage.objects
    FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id IN ('vision-images', 'permit-docs')
        AND (select auth.uid())::text = (storage.foldername(name))[1]
    );

DROP POLICY IF EXISTS storage_private_update_own ON storage.objects;
CREATE POLICY storage_private_update_own ON storage.objects
    FOR UPDATE
    TO authenticated
    USING (
        bucket_id IN ('vision-images', 'permit-docs')
        AND (select auth.uid())::text = (storage.foldername(name))[1]
    )
    WITH CHECK (
        bucket_id IN ('vision-images', 'permit-docs')
        AND (select auth.uid())::text = (storage.foldername(name))[1]
    );

DROP POLICY IF EXISTS storage_private_delete_own ON storage.objects;
CREATE POLICY storage_private_delete_own ON storage.objects
    FOR DELETE
    TO authenticated
    USING (
        bucket_id IN ('vision-images', 'permit-docs')
        AND (select auth.uid())::text = (storage.foldername(name))[1]
    );
