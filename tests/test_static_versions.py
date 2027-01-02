"""Lo que lleva `?v=` se guarda un año en el navegador: si cambia el fichero, tiene que cambiar el número."""
import importlib.util
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def _bump():
    spec = importlib.util.spec_from_file_location("bump_static", ROOT / "scripts" / "bump_static.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_nadie_se_queda_con_un_fichero_viejo():
    assert not _bump().problems(), "Ejecuta: python3 scripts/bump_static.py"


def test_el_guion_sube_el_numero_en_todas_las_paginas(tmp_path):
    b = _bump()
    b.WEB, b.REGISTRY = tmp_path / "web", tmp_path / "v.json"
    b.WEB.mkdir()
    (b.WEB / "a.css").write_text("uno")
    (b.WEB / "b.js").write_text('"/static/a.css?v=9"')
    for page in ("x.html", "y.html"):
        (b.WEB / page).write_text("/static/a.css?v=9 /static/b.js?v=3")
    b.main()
    assert not b.problems()
    (b.WEB / "a.css").write_text("dos")
    assert b.problems() == ["a.css: ha cambiado"]
    b.main()
    assert not b.problems()
    # Al cambiar el número dentro de b.js, b.js también es otro
    assert (b.WEB / "x.html").read_text() == (b.WEB / "y.html").read_text() == "/static/a.css?v=10 /static/b.js?v=4"
    b.main()
    assert "v=10" in (b.WEB / "x.html").read_text()
    shutil.rmtree(b.WEB)
