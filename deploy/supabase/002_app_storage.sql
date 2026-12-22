-- =============================================================================
-- Boletaria — 002_app_storage.sql (idempotente; ejecutar después de 001)
-- =============================================================================
-- Tablas que usa el servidor para guardar los datos de cada usuario. El disco de Cloud Run se borra
-- al apagarse la instancia, así que aquí vive todo lo que no se puede perder.
-- =============================================================================

-- 1. Documentos: cuenta (perfil, plan, permisos, zonas, colectas, informes, fotos), cupos y tope de Gemini.
--    `version` impide que dos instancias se pisen los cambios.
CREATE TABLE IF NOT EXISTS public.app_documents (
    key text PRIMARY KEY,
    user_id uuid REFERENCES auth.users(id) ON DELETE CASCADE,
    data jsonb NOT NULL,
    version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_app_documents_user_id ON public.app_documents (user_id);

DROP TRIGGER IF EXISTS trg_app_documents_updated_at ON public.app_documents;
CREATE TRIGGER trg_app_documents_updated_at
    BEFORE UPDATE ON public.app_documents
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- RLS sin ninguna política: solo entra el servidor. Incluye el plan contratado, y un usuario con la clave
-- pública no debe poder leerlo ni cambiárselo.
ALTER TABLE public.app_documents ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.app_documents FROM PUBLIC, anon, authenticated;

-- 2. La web y el móvil usan números para identificar setales, avisos y móviles; la 001 solo tenía uuid.
ALTER TABLE public.findings         ADD COLUMN IF NOT EXISTS num_id bigint GENERATED ALWAYS AS IDENTITY;
ALTER TABLE public.calendar_watches ADD COLUMN IF NOT EXISTS num_id bigint GENERATED ALWAYS AS IDENTITY;
ALTER TABLE public.push_tokens      ADD COLUMN IF NOT EXISTS num_id bigint GENERATED ALWAYS AS IDENTITY;

CREATE UNIQUE INDEX IF NOT EXISTS idx_findings_num_id         ON public.findings (num_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_calendar_watches_num_id ON public.calendar_watches (num_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_push_tokens_num_id      ON public.push_tokens (num_id);

-- El móvil puede no decir su plataforma
ALTER TABLE public.push_tokens DROP CONSTRAINT IF EXISTS push_tokens_platform_check;

-- 3. Permisos explícitos: los proyectos nuevos de Supabase pueden no darlos por defecto.
GRANT USAGE ON SCHEMA public TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON public.app_documents, public.findings, public.calendar_watches, public.push_tokens, public.contact_messages
    TO service_role;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO service_role;

-- 4. Archivos: fotos, justificantes de permisos e informes PDF. Privado y sin políticas: solo el servidor.
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'boletaria-media', 'boletaria-media', false, 20971520,
    ARRAY['application/pdf', 'image/jpeg', 'image/png', 'image/webp']
)
ON CONFLICT (id) DO NOTHING;

-- La API tarda unos segundos en ver las columnas nuevas; esto la avisa.
NOTIFY pgrst, 'reload schema';
