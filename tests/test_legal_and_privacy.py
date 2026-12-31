"""Legal pages, hidden data in photos and the map library served from home."""

import io
import json
import logging
from pathlib import Path
import re

from PIL import Image, features as pil_features
import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.account.store import without_hidden_data
from boletus_madrid.api import legal_pages
from boletus_madrid.api.server import create_app
from boletus_madrid.config import CONFIG_DIR, PROJECT_ROOT

WEB = PROJECT_ROOT / "web"


@pytest.fixture()
def client(tmp_path):
    return create_app(account_path=tmp_path / "account.json").test_client()


def test_legal_pages_open_without_an_account(client, monkeypatch):
    monkeypatch.setenv("BOLETARIA_PRIVATE_GATE", "1")
    assert client.get("/finde").status_code == 302  # the rest of the site stays closed
    for path, words in (("/privacidad", "Agencia Española de Protección de Datos"), ("/aviso-legal", "91 562 04 20")):
        page = client.get(path)
        text = page.get_data(as_text=True)
        assert page.status_code == 200 and words in text and "{{" not in text
        assert 'class="private-gate-locked"' in text
        assert page.headers.get("Cache-Control") == "no-store"


def test_owner_details_are_filled_in_or_clearly_missing(tmp_path):
    empty = legal_pages.load_owner(tmp_path / "no-existe.json")
    assert "[Falta: nombre del titular]" in legal_pages.render(WEB / "privacidad.html", empty)
    full = {k: f"dato <{k}>" for k in legal_pages.FIELDS}
    text = legal_pages.render(WEB / "aviso_legal.html", full)
    assert "dato &lt;nif&gt;" in text and "Falta:" not in text and legal_pages.missing_fields(full) == []


def test_production_warns_while_the_owner_is_missing(tmp_path, monkeypatch, caplog):
    monkeypatch.setenv("BOLETARIA_ENV", "production")
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "una-clave-propia")
    monkeypatch.setattr(legal_pages, "load_owner", lambda: dict.fromkeys(legal_pages.FIELDS, ""))
    with caplog.at_level(logging.ERROR):
        create_app(account_path=tmp_path / "account.json")
    assert "legal_owner.json" in caplog.text


def test_every_footer_links_to_them():
    pages = [p for p in WEB.glob("*.html") if "Todos los derechos reservados" in p.read_text(encoding="utf-8")]
    assert len(pages) >= 15
    for page in [*pages, WEB / "finde.html", WEB / "login.html"]:
        text = page.read_text(encoding="utf-8")
        assert 'href="/privacidad"' in text and 'href="/aviso-legal"' in text, page.name


def _photo(fmt="JPEG"):
    img = Image.new("RGB", (80, 40), (150, 90, 40))
    exif = Image.Exif()
    exif[0x0112] = 6  # turned phone
    exif[0x010F] = "Marca del movil"
    if hasattr(exif, "get_ifd"):
        exif.get_ifd(0x8825).update({1: "N", 2: (40.0, 49.0, 44.4), 3: "W", 4: (3.0, 49.0, 51.6)})
    out = io.BytesIO()
    img.save(out, format=fmt, exif=exif)
    return out.getvalue()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_a_saved_photo_does_not_say_where_it_was_taken(fmt):
    if fmt == "WEBP" and not pil_features.check("webp"):
        pytest.skip("Pillow build without WebP support")
    raw = _photo(fmt)
    raw_exif = Image.open(io.BytesIO(raw)).getexif()
    assert raw_exif.get(0x010F) == "Marca del movil"
    if hasattr(raw_exif, "get_ifd") and int(Image.__version__.split(".")[0]) >= 9:
        assert raw_exif.get_ifd(0x8825)
    clean = Image.open(io.BytesIO(without_hidden_data(raw)))
    assert not dict(clean.getexif()) and clean.format == fmt
    assert clean.size == (40, 80)  # still the right way up


def test_the_gallery_keeps_the_clean_photo_and_does_not_train_with_it(tmp_path):
    store = AccountStore(account_path=tmp_path / "account.json")
    meta = store.save_vision_image(_photo(), "seta.jpg", {})
    _, content = store.get_vision_image_file(meta["id"])
    assert not dict(Image.open(io.BytesIO(content)).getexif())
    assert meta["training_pool"] is False
    with pytest.raises(ValueError):  # keeping it as it came could keep the place too
        without_hidden_data(b"esto no es una foto")


def test_permit_photo_uploads_strip_exif_and_keep_orientation(tmp_path):
    store = AccountStore(account_path=tmp_path / "account.json")
    p1 = store.add_permit(
        coto_name="Coto Rascafría",
        code="CM-2027-01",
        document_bytes=_photo("JPEG"),
        document_filename="permiso.jpg",
        document_mime="image/jpeg",
    )
    _, saved_bytes = store.get_permit_document(p1["id"])
    img1 = Image.open(io.BytesIO(saved_bytes))
    assert not dict(img1.getexif()) and img1.size == (40, 80)

    store.attach_permit_document(p1["id"], _photo("PNG"), "permiso2.png", "image/png")
    _, saved_bytes2 = store.get_permit_document(p1["id"])
    img2 = Image.open(io.BytesIO(saved_bytes2))
    assert not dict(img2.getexif()) and img2.size == (40, 80)


def test_the_map_library_comes_from_our_own_server(client):
    for page in ("index.html", "cuenta.html", "dev.html"):
        refs = re.findall(r'(?:src|href)="(/static/vendor/[^"]+)"', (WEB / page).read_text(encoding="utf-8"))
        assert len(refs) == 2
        for ref in refs:
            resp = client.get(ref)
            assert resp.status_code == 200
            assert "immutable" in (resp.headers.get("Cache-Control") or "")
            assert "max-age=31536000" in (resp.headers.get("Cache-Control") or "")
    mobile = (PROJECT_ROOT / "mobile/src/components/Map3DCanvas.tsx").read_text(encoding="utf-8")
    assert "unpkg.com" not in mobile and "/static/vendor/maplibre-gl-4.7.1/maplibre-gl.js" in mobile
    assert (WEB / "vendor/maplibre-gl-4.7.1/LICENSE.txt").exists()


def test_the_frost_figure_matches_its_study_and_the_correction_in_use():
    study = json.loads((PROJECT_ROOT / "data/validation/frost_correction_study.json").read_text(encoding="utf-8"))
    pct = study["nueva, en días no vistos"]["heladas_detectadas_pct"]
    assert json.loads((CONFIG_DIR / "orographic_calibration.json").read_text(encoding="utf-8"))["version"].startswith("2.3")
    for page in ("ayuda.html", "ayuda_modelo.html"):
        text = (WEB / page).read_text(encoding="utf-8")
        assert f"{pct} % de noches" in text and "56 % de noches" not in text


def test_no_page_says_that_a_photo_rules_out_poisonous_mushrooms():
    for page in [*WEB.glob("*.html"), *WEB.glob("*.js")]:
        text = page.read_text(encoding="utf-8")
        assert not re.search(r"100(,0)? ?% (de )?(descart|de las especies t)", text), page.name


def test_every_public_page_says_something_when_its_link_is_shared():
    for name in ("landing", "planes", "qa", "compromiso", "contacto", "ayuda", "ayuda_especies", "recolector", "finde", "login", "cuenta"):
        text = (WEB / f"{name}.html").read_text(encoding="utf-8")
        assert 'name="description"' in text and 'property="og:image"' in text, name
    assert (WEB / "images" / "compartir.jpg").exists()


def test_the_data_we_reuse_is_credited():
    text = (WEB / "aviso_legal.html").read_text(encoding="utf-8")
    assert all(who in text for who in ("AEMET", "Instituto Geográfico Nacional", "Mapa Forestal de España", "Copernicus", "GBIF"))


def test_the_collections_behind_the_boletus_score_are_credited():
    """CC BY asks for it as soon as what was learnt from them is shown."""
    import csv
    text = (WEB / "aviso_legal.html").read_text(encoding="utf-8")
    with (WEB.parent / "docs/knowledge/meteo/MODELO_CONGELADO_CREDITOS.csv").open(encoding="utf-8") as f:
        assert all(row["enlace"] in text for row in csv.DictReader(f))


def test_castilla_y_leon_maps_are_credited_as_their_licence_asks():
    """Decreto 27/2012: para cobrar hay que citar a la Junta y avisar de que sus mapas son gratis en jcyl.es."""
    text = (WEB / "aviso_legal.html").read_text(encoding="utf-8")
    assert "©Junta de Castilla y León" in text and "gratis en <a href=\"https://www.jcyl.es\"" in text
    assert "© CN Instituto Geológico y Minero de España (IGME)" in text  # el suelo de las comarcas nuevas
    assert "MITECO" in text and "Castilla-La Mancha" in text
