"""Open every link that the «Sacar el permiso» button can give and check that it is still the right coto, and that the boxes the
phone fills in (mobile/src/permits/portals.json) are still there.

Uses the network, so it is not part of the tests. Run it before every season and whenever a permit changes:
    PYTHONPATH=src python3 scripts/check_permit_links.py
It only opens public pages: it fills in nothing and buys nothing.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from http.cookiejar import CookieJar
import html
import json
import re
import sys
import unicodedata
from urllib.parse import urljoin
import urllib.request

from boletus_madrid import closed_days
from boletus_madrid.config import PROJECT_ROOT
from boletus_madrid.geo.legal_official import load_legal_refs
from boletus_madrid.permit_links import DAYS_AHEAD, permit_link
from boletus_madrid.recolector.dates import today_madrid

# What the page must say, by a piece of its address. The rest must at least open and say the name of the coto
EXPECTED = {
    "acotado/montes-de-soria": "PMSO-50001", "acotado/montes-de-segovia": "SG-50002", "acotado/montes-comunidad-castilla-y-leon-en-segovia": "SG-50005",
    "acotado/gredos": "AV-50003", "acotado/demanda-san-millan": "BU-50017", "carrito?a=27": "Disponibilidad", "solicitar_permiso?a=28": "Disponibilidad",
    "pinaresdeurbion.es": "Pinares de Urbión", "micocebollera.com": "Listado de áreas", "setaspedrizasanblas.es": "Selecciona tu permiso", "boletin.dguadalajara.es": "", ".pdf": "",
}


FORMS = ("expedicion_permiso_online", "/carrito?", "/solicitar_permiso?", "/permiso-recolector-")  # the links that open the form itself
PORTALS = json.loads((PROJECT_ROOT / "mobile" / "src" / "permits" / "portals.json").read_text(encoding="utf-8"))


def plain(text: str) -> str:
    return unicodedata.normalize("NFKD", html.unescape(re.sub(r"<[^>]+>", " ", text))).encode("ascii", "ignore").decode().lower()


def read(url: str) -> tuple:
    """The page after its redirects, also those that come in a `Refresh` header, as in the portal of Castilla y León."""
    web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    web.addheaders = [("User-Agent", "Mozilla/5.0")]
    for _ in range(3):
        with web.open(url, timeout=40) as r:
            body, url, refresh = r.read().decode("utf-8", "ignore"), r.geturl(), r.headers.get("Refresh") or ""
        target = re.search(r"url=(\S+)", refresh, re.I)
        if not target:
            break
        url = urljoin(url, target.group(1))
    return body, url


def check(job: tuple) -> tuple:
    name, url = job
    wanted = next((w for piece, w in EXPECTED.items() if piece in url), name.split(" de ")[-1].split(" (")[0])
    try:
        page, where = read(url)
        if plain(wanted) not in plain(page):
            return name, url, f"REVISAR: no aparece «{wanted}»"
        fields = next((p["fields"] for p in PORTALS if where.split("/")[2] in p["hosts"]), {}) if any(x in url for x in FORMS) else {}
        gone = [f for f in fields if f'name="{f.split("*")[0]}' not in page]
        return name, url, f"REVISAR: faltan casillas {gone}" if gone else "bien, y se rellena" if fields else "bien"
    except Exception as e:  # noqa: BLE001 — a portal that is down is a result, not a failure of the script
        return name, url, f"NO ABRE: {e}"


def main() -> int:
    today = today_madrid()
    jobs = set()
    for ref in load_legal_refs().values():
        for ahead in (*range(DAYS_AHEAD + 1), *range(30, 37)):  # the links with the day and, a month later, the general one
            day = (today + timedelta(days=ahead)).isoformat()
            if not closed_days.closes(ref, day):
                link = permit_link(ref, day, today)
                if link.get("permit_button"):
                    jobs.add((str(ref["municipality"]), link["permit_url"]))
    with ThreadPoolExecutor(6) as pool:
        rows = sorted(pool.map(check, sorted(jobs)), key=lambda r: (r[2].startswith("bien"), r))
    for name, url, state in rows:
        print(f"{state:42s} {name:34s} {url}")
    bad = sum(not state.startswith("bien") for *_, state in rows)
    print(f"\n{len(rows) - bad} de {len(rows)} enlaces, bien")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
