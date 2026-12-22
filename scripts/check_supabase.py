#!/usr/bin/env python3
"""Comprueba que el proyecto de Supabase está listo para guardar los datos de los usuarios.

Escribe un documento y un archivo de prueba, los lee, los borra y no toca nada más. No imprime claves.

    SUPABASE_URL=https://xxxx.supabase.co SUPABASE_SERVICE_ROLE_KEY=... \\
        PYTHONPATH=src python3 scripts/check_supabase.py
"""

import os
import sys
from uuid import uuid4

from boletus_madrid.storage import MediaStorage
from boletus_madrid.storage.supabase_data import DocumentConflict, SupabaseDocuments, SupabaseRest

RUN_002 = "Ejecuta deploy/supabase/002_app_storage.sql en el SQL Editor de Supabase."


def main() -> int:
    try:
        rest = SupabaseRest(os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""))
    except RuntimeError as exc:
        print(f"[FALLO] {exc}")
        return 1
    docs = SupabaseDocuments(rest)
    media = MediaStorage(backend="supabase", supabase_url=rest.url, supabase_key=rest.key)
    name = f"prueba-{uuid4().hex[:12]}"

    def table(table_name, columns):
        rest.request("GET", table_name, {"select": columns, "limit": "1"})

    def document():
        try:
            assert docs.put(name, {"ok": True}, version=0) == 1, "no se creó"
            assert docs.get(name) == ({"ok": True}, 1), "no se leyó igual"
            try:
                docs.put(name, {"ok": False}, version=0)
            except DocumentConflict:
                return
            raise AssertionError("aceptó un cambio sobre una versión antigua")
        finally:
            docs.delete(name)

    def file():
        key = f"{name}/prueba.pdf"
        try:
            media.put_bytes(key, b"%PDF-1.4 prueba", content_type="application/pdf")
            assert media.get_bytes(key) == b"%PDF-1.4 prueba", "no se leyó igual"
        finally:
            media.delete_prefix(name)
        assert media.get_bytes(key) is None, "no se borró"

    checks = [
        ("Tabla de setales", lambda: table("findings", "num_id,finding_date"), RUN_002),
        ("Tabla de días vigilados", lambda: table("calendar_watches", "num_id"), RUN_002),
        ("Tabla de móviles", lambda: table("push_tokens", "num_id"), RUN_002),
        ("Tabla de mensajes", lambda: table("contact_messages", "id"), "Ejecuta antes 001_init_schema.sql."),
        ("Guardar una cuenta", document, RUN_002),
        ("Guardar un archivo", file, "Crea el bucket privado «boletaria-media» (lo hace el script 002)."),
    ]
    failed = 0
    for label, check, hint in checks:
        try:
            check()
            print(f"[OK]    {label}")
        except Exception as exc:  # show every problem in one run
            failed += 1
            wrong_key = "(401)" in str(exc)
            print(f"[FALLO] {label}: {exc}\n        {'La clave o la dirección no son correctas.' if wrong_key else hint}")
    print("Todo listo." if not failed else f"{failed} comprobaciones han fallado. No despliegues todavía.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
