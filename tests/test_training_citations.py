"""Stored citations: only open licences can be used to fit, and nobody's name or exact spot is kept."""

import csv
from pathlib import Path
import re

FOLDER = Path(__file__).resolve().parents[1] / "data" / "training"


def rows(name):
    with (FOLDER / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_only_open_licences_are_stored_in_full():
    free = rows("citas_libres_1975_2009.csv")
    assert len(free) > 400 and {r["licencia"] for r in free} == {"CC0", "CC BY"}
    exam = rows("citas_solo_examen_1975_2009.csv")
    assert set(exam[0]) == {"seta", "gbif_id", "dataset"}, "De las no comerciales solo se guarda el número"
    assert not {r["gbif_id"] for r in free} & {r["gbif_id"] for r in exam}


def test_no_names_and_places_rounded_to_a_kilometre():
    for r in rows("citas_libres_1975_2009.csv"):
        assert "ob" not in r and "recordedBy" not in r
        assert re.fullmatch(r"-?\d+\.\d{1,2}", r["lat"]) and re.fullmatch(r"-?\d+\.\d{1,2}", r["lon"])
        assert "1975-01-02" <= r["fecha"] <= "2009-12-31"


def test_every_source_is_credited():
    credited = {r["dataset"]: int(r["citas_usadas"]) for r in rows("citas_libres_creditos.csv")}
    free = rows("citas_libres_1975_2009.csv")
    assert set(credited) == {r["dataset"] for r in free} and sum(credited.values()) == len(free)
