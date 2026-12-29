"""/privacidad and /aviso-legal: the text lives in web/, the owner's details in config/legal_owner.json."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Dict, List

from ..config import CONFIG_DIR

OWNER_PATH = CONFIG_DIR / "legal_owner.json"
FIELDS = {
    "nombre": "nombre del titular", "nif": "NIF", "domicilio": "domicilio", "correo": "correo de contacto",
    "region_supabase": "país donde Supabase guarda los datos",
}


def load_owner(path: Path = OWNER_PATH) -> Dict[str, str]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = {}
    return {k: str(raw.get(k) or "").strip() for k in FIELDS}


def missing_fields(owner: Dict[str, str]) -> List[str]:
    return [label for key, label in FIELDS.items() if not owner[key]]


def render(page: Path, owner: Dict[str, str], *, locked: bool = False) -> str:
    text = page.read_text(encoding="utf-8")
    for key, label in FIELDS.items():
        value = html.escape(owner[key]) if owner[key] else f'<mark class="pendiente">[Falta: {label}]</mark>'
        text = text.replace("{{" + key + "}}", value)
    if locked:
        text = text.replace("<body>", '<body class="private-gate-locked">', 1)
    return text
