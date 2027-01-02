#!/usr/bin/env python3
"""Sube el `?v=` de los ficheros de la web que han cambiado, en todas las páginas a la vez.

El navegador guarda un año lo que lleva `?v=`: si cambia el contenido y no el número, la gente sigue viendo lo viejo.
Lo vigila tests/test_static_versions.py. La huella de cada fichero está en config/static_versions.json.

Uso:  python3 scripts/bump_static.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Dict, List, Set

ROOT = Path(__file__).resolve().parents[1]
WEB, REGISTRY = ROOT / "web", ROOT / "config" / "static_versions.json"
LINK = re.compile(r"/static/([\w./-]+)\?v=(\w+)")


def pages() -> List[Path]:
    return sorted(p for p in WEB.rglob("*") if p.suffix in (".html", ".js", ".css") and "vendor" not in p.parts)


def in_use() -> Dict[str, Set[str]]:
    """Las versiones con que se pide cada fichero."""
    found: Dict[str, Set[str]] = {}
    for page in pages():
        for name, version in LINK.findall(page.read_text(encoding="utf-8")):
            found.setdefault(name, set()).add(version)
    return found


def sha(name: str) -> str:
    return hashlib.sha256((WEB / name).read_bytes()).hexdigest()[:16]


def problems() -> List[str]:
    known = json.loads(REGISTRY.read_text(encoding="utf-8"))
    out = []
    for name, versions in sorted(in_use().items()):
        if not (WEB / name).is_file():
            out.append(f"{name}: no existe")
        elif len(versions) > 1:
            out.append(f"{name}: se pide con versiones distintas, {sorted(versions)}")
        elif known.get(name) != {"v": next(iter(versions)), "sha": sha(name)}:
            out.append(f"{name}: ha cambiado")
    return out


def main() -> None:
    known = json.loads(REGISTRY.read_text(encoding="utf-8")) if REGISTRY.exists() else {}
    # Un fichero puede nombrar a otro (un .js que pide una imagen): al subir uno cambia el que lo nombra
    for _ in range(5):
        changed = False
        for name, versions in sorted(in_use().items()):
            old, now = known.get(name, {}), max(versions, key=lambda v: (len(v), v))
            stale = old.get("sha") not in (None, sha(name)) and old.get("v") == now
            new = str(int(now) + 1) if stale and now.isdigit() else now
            if new != now or len(versions) > 1:
                for page in pages():
                    text = page.read_text(encoding="utf-8")
                    fixed = re.sub(rf"(/static/{re.escape(name)}\?v=)\w+", rf"\g<1>{new}", text)
                    if fixed != text:
                        page.write_text(fixed, encoding="utf-8")
                print(f"{name}: {' y '.join(sorted(versions))} → {new}")
                changed = True
            known[name] = {"v": new, "sha": sha(name)}
        if not changed:
            break
    used = in_use()
    REGISTRY.write_text(json.dumps({k: known[k] for k in sorted(known) if k in used}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
