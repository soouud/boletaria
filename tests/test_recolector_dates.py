"""Dates written in the chat. Today is fixed on Tuesday 22 December 2026 unless stated otherwise."""

from datetime import date

import pytest

from boletus_madrid.recolector.dates import find_date

TODAY = date(2026, 12, 22)


@pytest.mark.parametrize("message, expected", [
    ("¿Puedo ir hoy?", "2026-12-22"), ("¿Qué tal mañana?", "2026-12-23"), ("¿Y pasado mañana?", "2026-12-24"),
    ("mañana por la mañana", "2026-12-23"), ("¿Llovió ayer?", "2026-12-21"),
    ("¿Puedo ir el sábado?", "2026-12-26"), ("este martes", "2026-12-22"), ("el próximo martes", "2026-12-29"),
    ("el domingo que viene", "2026-12-27"), ("¿cómo estuvo el sábado pasado?", "2026-12-19"), ("¿llovió el lunes?", "2026-12-21"),
    ("este fin de semana", "2026-12-26"), ("el finde", "2026-12-26"),
    ("en 10 días", "2027-01-01"), ("dentro de una semana", "2026-12-29"), ("en dos semanas", "2027-01-05"), ("hace 3 días", "2026-12-19"),
    ("la semana que viene", "2027-01-02"), ("el mes que viene", "2027-01-15"),
    ("el 20 de octubre", "2027-10-20"), ("el 20 de octubre de 2026", "2026-10-20"), ("sábado 26 de diciembre", "2026-12-26"),
    ("¿cómo estaba el 20 de octubre?", "2026-10-20"), ("el veinte de octubre", "2027-10-20"), ("1 de nov", "2027-11-01"),
    ("el primero de noviembre", "2027-11-01"), ("día 24 de diciembre", "2026-12-24"),
    ("el 24/12", "2026-12-24"), ("20/10/2026", "2026-10-20"), ("20-10-26", "2026-10-20"), ("2026-10-20", "2026-10-20"),
    ("del 10 al 15 de octubre", "2027-10-10"), ("el 9 y 10 de octubre", "2027-10-09"),
    ("en julio", "2027-07-15"), ("a principios de octubre", "2027-10-05"), ("a finales de septiembre", "2027-09-25"),
    ("octubre de 2025", "2025-10-15"), ("en otoño", "2027-10-25"), ("en verano", "2027-08-01"),
    ("en el puente de Todos los Santos", "2027-11-01"), ("en Navidad", "2026-12-25"),
])
def test_understands(message, expected):
    assert find_date(message, TODAY, TODAY).day.isoformat() == expected


@pytest.mark.parametrize("message", [
    "¿Puedo ir a la Morcuera?", "¿se puede ir por la mañana?", "por las mañanas", "¿abren los sábados?", "¿y los fines de semana?",
    "mayor potencial", "a 1.200 m", "MUP 115", "5 kg por persona", "es un 10/10", "¿Puedo ir a Santo Domingo?", "¿cuántos días dura el permiso?",
    "¿cuál es la mejor semana?", "lluvia de los últimos 25 días", "un marco de permisos", "Las Navas del Marqués", "quiero 2 cestas",
    "¿Qué lluvia ha caído?", "dame una zona con castaños", "¿Puedo ir a Casillas?",
])
def test_leaves_other_text_alone(message):
    assert find_date(message, TODAY, TODAY) is None


def test_weekend_when_already_in_it():
    sunday = date(2026, 12, 27)
    assert find_date("este fin de semana", sunday, sunday).day == sunday
    assert find_date("el próximo fin de semana", sunday, sunday).day == date(2027, 1, 2)


def test_month_already_open_in_the_app_wins():
    assert find_date("¿y el 25 de octubre?", date(2026, 10, 20), TODAY).day == date(2026, 10, 25)


def test_relative_dates_count_from_today_not_from_the_app():
    assert find_date("mañana", date(2026, 10, 20), TODAY).day == date(2026, 12, 23)


def test_says_what_it_assumed():
    period = find_date("en julio", TODAY, TODAY)
    assert (period.start, period.end) == (date(2027, 7, 1), date(2027, 7, 31)) and "«en julio»" in period.notes[0]
    assert "no has puesto el año" in find_date("el 20 de octubre", TODAY, TODAY).notes[0]
    assert find_date("el sábado", TODAY, TODAY).notes == []
    for wrong in ("el 31 de junio", "el 30/02"):
        bad = find_date(wrong, TODAY, TODAY)
        assert bad.day == TODAY and "no existe" in bad.notes[0]
    assert "varias fechas" in find_date("¿el 24 de diciembre o el 3 de enero?", TODAY, TODAY).notes[-1]


def test_date_is_removed_from_the_place_search():
    assert find_date("¿Puedo ir a Casillas el 1 de noviembre?", TODAY, TODAY).rest.replace(" ,", "").split()[:4] == ["¿Puedo", "ir", "a", "Casillas"]


def test_nfd_unicode_past_seasons_and_puentes():
    import unicodedata
    from boletus_madrid.recolector.dates import today_madrid

    assert isinstance(today_madrid(), date)
    for msg, expected in (
        (unicodedata.normalize("NFD", "¿Qué tal mañana?"), "2026-12-23"),
        (unicodedata.normalize("NFD", "¿Puedo ir el sábado?"), "2026-12-26"),
        (unicodedata.normalize("NFD", "¿Puedo ir en otoño?"), "2027-10-25"),
        ("¿cómo fue el otoño pasado?", "2026-10-25"),
        ("en diciembre pasado", "2025-12-15"),
        ("¿qué tal el puente de noviembre?", "2027-11-01"),
        ("¿qué tal el puente de mayo?", "2027-05-01"),
    ):
        got = find_date(msg, TODAY, TODAY)
        assert got is not None and got.day.isoformat() == expected, (msg, got)
