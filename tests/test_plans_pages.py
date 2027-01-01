"""Prices live in several screens: they must all say the same."""

from html import unescape
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("web/planes.html", "web/negocio.html", "web/qa.html")


def text(name):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", (ROOT / name).read_text(encoding="utf-8"))))


@pytest.mark.parametrize("name", PAGES)
def test_every_page_shows_the_same_plans(name):
    page = text(name)
    for price in ("44,90 €", "24,90 €", "29 €", "0 €"):
        assert price in page, price
    for plan in ("Gratis", "Pro", "Pase de temporada", "Fundadores", "Guía"):
        assert plan in page, plan
    assert "otoño de 2027" in page


@pytest.mark.parametrize("name", (*PAGES, "mobile/src/screens/SettingsScreen.tsx"))
def test_retired_plans_and_prices_are_gone(name):
    page = text(name) if name.endswith(".html") else (ROOT / name).read_text(encoding="utf-8")
    for old in ("Pro+", "99,00", "8,99", "16,99", "39,00", "5,90", "199 €", "1.800 €", "390 €", "200 consultas",
                "+2 días", "3 consultas", "3 al mes", "5 setales"):
        assert not re.search(r"(?<![\d.])" + re.escape(old), page), old  # «390 €», but not «23.390 €»


def test_the_investors_page_makes_no_unproven_claims():
    page = text("web/negocio.html").lower()
    for claim in ("federad", "auditad", "cifrad", "298.000", "145 entidades", "453", "ltv"):
        assert claim not in page, claim
    assert "no se ha comprobado con salidas de campo" in page


def test_privacy_promises_match_what_the_code_does():
    page = text("web/qa.html")
    for claim in ("federado", "privacidad diferencial", "100 % privados", "cuarentena"):
        assert claim not in page, claim
    assert "Ningún otro usuario puede ver tus setales" in page and "Hoy no." in page and "Aprende reglas, nunca lugares" in page
