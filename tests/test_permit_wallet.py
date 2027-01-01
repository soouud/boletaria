"""La cartera enseña el permiso de verdad, y el mapa no manda a sitios ni dice kilos que no nos constan."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.api.server import create_app
from boletus_madrid.geo.legal_official import load_legal_refs
from boletus_madrid.permit_links import permit_plan
from boletus_madrid.recolector.context_builder import evaluate_permit_access
from boletus_madrid.storage.permit_metrics import PermitFunnelStore

ROOT = Path(__file__).resolve().parents[1]
PERMITS = ROOT / "mobile" / "src" / "permits"
TODAY = date(2027, 10, 1)


def _read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_no_hay_dibujos_con_pinta_de_qr():
    files = [*(ROOT / "web").glob("*.html"), *(ROOT / "web").glob("*.js"), *(ROOT / "mobile" / "src").rglob("*.tsx")]
    for f in files:
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"buildQrSvg|DeterministicQr|QR-like|códigos? QR\b(?! /)|cartera QR", text), f.name


def test_los_kilos_salen_solo_si_constan(tmp_path):
    refs = load_legal_refs()
    assert permit_plan(refs["20"], "2027-10-09", TODAY)["quota_kg"] is None  # Valsaín: no lo dice
    assert permit_plan(refs["584"], "2027-10-02", TODAY)["quota_kg"] == 3  # El Rasillo
    store = AccountStore(tmp_path / "a.json")
    unknown = store.add_permit("Montes de Valsaín", code="V-1", valid_from="2027-10-01", valid_to="2027-10-31", daily_quota_kg="")
    assert unknown["daily_quota_kg"] is None and store.add_permit("Otro", code="O-1", daily_quota_kg="3")["daily_quota_kg"] == 3
    told = evaluate_permit_access({**refs["20"], "zone_id": 1}, zone_id="segovia_montes", zone_name="Segovia", target_date_iso="2027-10-09", user_permits=[unknown])
    assert told["status"] == "authorized" and "cupo" not in told["detail_es"] and told["matching_permit"]["daily_quota_kg"] is None
    web = _read("web/app.js") + _read("web/recolector.html")
    assert "permitPlanAttr(d.legal.permit_plan)" in web and "data-bpa" not in web  # lo dice el servidor, no un 5 escrito a mano


def test_el_recordatorio_usa_las_fechas_guardadas():
    js = _read("web/permit_assistant.js")
    assert "downloadIcsReminder(state.saved)" in js and "from: fromVal" in js
    assert "Se guarda cifrado" not in js and ".bpa-dialog strong { color: inherit; }" in js and "plan.note" in js


def test_ningun_aparcamiento_es_un_acceso_de_emergencia():
    data = json.loads(_read("config/parkings.json"))
    names = [p["name"] for p in data["parkings"]]
    assert data["count"] == len(names) > 300 and "OpenStreetMap" in data["attribution"]
    bad = re.compile(r"emergencia|obstaculiz|privad|minusv|camiones|camping|provisional", re.I)
    assert not [n for n in names if bad.search(n)] and not [n for n in names if len(n) > 60]
    assert 'tags.get("name") or tags.get("description")' not in _read("scripts/build_parkings.py")


def test_carreteras_del_mapa_oficial_y_creditos(tmp_path):
    js = _read("web/app.js")
    assert "World_Transportation" not in js and "LAYER=IGNBaseOrto" in js and "scne.es" in js and "colaboradores de OpenStreetMap" in js
    assert "openstreetmap.org/copyright" in _read("web/aviso_legal.html")
    client = create_app(account_path=tmp_path / "a.json").test_client()
    assert "OpenStreetMap" in client.get("/api/parkings?zones=rioja_cameros").get_json()["attribution"]


def test_el_contador_no_apunta_lo_que_no_existe_y_tiene_freno(tmp_path):
    store = PermitFunnelStore(local_path=tmp_path / "f.json")
    for i in range(30):
        store.record(step="opened", coto=f"Ana Pérez 1234567{i}Z", portal_host=f"malo{i}.example")
    doc = json.loads((tmp_path / "f.json").read_text(encoding="utf-8"))
    assert list(doc["by_coto"]) == ["Otro"] and not doc["by_coto"]["Otro"]["portal_host"]
    client = create_app(account_path=tmp_path / "a.json").test_client()
    codes = [client.post("/api/metrics/permit-funnel", json={"step": "opened"}).status_code for _ in range(60)]
    assert codes[0] == 202 and codes[-1] == 429


def test_cambiar_el_pdf_avisa_al_telefono(tmp_path):
    store = AccountStore(tmp_path / "a.json")
    pdf = b"%PDF-1.4\n%%EOF"
    first = store.add_permit("El Rasillo", document_bytes=pdf, document_filename="p.pdf", document_mime="application/pdf")
    again = store.attach_permit_document(first["id"], pdf, "q.pdf", "application/pdf")
    assert first["document_at"] and again["document_at"] >= first["document_at"]


def test_los_interruptores_prometen_solo_lo_que_se_manda():
    settings = _read("mobile/src/screens/SettingsScreen.tsx")
    assert "Recordatorio de permisos y cotos" in settings
    for nobody in ("Alertas de brotación óptima", "Lluvias y ventana +10 días", "Avisos de Recolector+"):
        assert nobody not in settings


@pytest.mark.skipif(shutil.which("node") is None, reason="sin Node")
def test_las_copias_del_telefono(tmp_path):
    source = (PERMITS / "papers.ts").read_text(encoding="utf-8")
    line = 'import { Directory, File, Paths } from "expo-file-system";\n'
    assert source.count(line) == 1
    (tmp_path / "papers.ts").write_text(source.replace(line, "const { Directory, File, Paths } = (globalThis as any).fs;\n"), encoding="utf-8")
    (tmp_path / "run.mjs").write_text("""
const disk = new Map(), asked = [];
class Directory { constructor(...p) { this.uri = p.map((x) => x.uri || x).join("/"); } get exists() { return disk.has(this.uri); } create() { disk.set(this.uri, 1); }
  list() { return [...disk.keys()].filter((k) => k.startsWith(this.uri + "/")).map((k) => new File(k)); } delete() { for (const k of [...disk.keys()]) if (k.startsWith(this.uri)) disk.delete(k); } }
class File extends Directory { get name() { return this.uri.split("/").pop(); } delete() { disk.delete(this.uri); } async move(to) { disk.delete(this.uri); disk.set(to.uri, 1); }
  static async downloadFileAsync(url, to, o) { asked.push([url, o.headers.Authorization]); disk.set(to.uri, 1); if (url.includes("corta")) throw new Error("sin cobertura"); return to; } }
globalThis.fs = { Directory, File, Paths: { document: "docs" } };
const m = await import("./papers.ts"), P = (id, o) => ({ id, has_document: true, valid_to: "2027-10-09", document_ext: ".pdf", document_at: "2027-10-01T10:00:00Z", ...o });
const files = () => [...disk.keys()].filter((k) => k !== "docs/permisos").map((k) => k.slice(14)).sort(), out = {};
const list = [P("a"), P("corta"), P("b", { document_ext: ".jpg" }), P("viejo", { valid_to: "2026-10-09" }), P("muestra", { is_demo: true }), P("nada", { has_document: false }), P("../../x")];
await m.keepPapers(list, "https://s/", "tok", "2027-10-02"); out.first = files(); out.asked = asked.length; out.head = asked[0];
await m.keepPapers(list.slice(0, 1), "https://s", "tok", "2027-10-02"); out.onlyA = files(); out.again = asked.length;
const changed = P("a", { document_at: "2027-10-03T10:00:00Z" }); out.stale = m.localPaper(changed); await m.keepPapers([changed], "https://s", null, "2027-10-02"); out.changed = files();
await m.forgetPapers(); out.gone = [...disk.keys()];
console.log(JSON.stringify(out));
""", encoding="utf-8")
    done = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    if done.returncode and "bad option" in done.stderr:
        pytest.skip("Node demasiado antiguo para leer TypeScript")
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    assert out["asked"] == 3 and out["head"] == ["https://s/api/account/permits/a/document", "Bearer tok"]
    assert [f for f in out["first"] if not f.endswith(".part")] == ["a_20271001100000.pdf", "b_20271001100000.jpg"]  # ni caducados, ni muestras, ni rutas raras
    assert out["onlyA"] == ["a_20271001100000.pdf"] and out["again"] == 3  # no lo baja dos veces, y limpia lo cortado
    assert out["stale"] is None and out["changed"] == ["a_20271003100000.pdf"] and out["gone"] == []
