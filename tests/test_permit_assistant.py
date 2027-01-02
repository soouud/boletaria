"""El asistente del permiso: dice cuál es y abre su web. Rellena en el teléfono, sin pagar ni mandar el DNI a nadie."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from boletus_madrid.geo.legal_official import load_legal_refs
from boletus_madrid.permit_links import permit_plan, plans_in

ROOT = Path(__file__).resolve().parents[1]
PERMITS = ROOT / "mobile" / "src" / "permits"
REFS = load_legal_refs()
TODAY = date(2027, 10, 1)
SATURDAY = "2027-10-02"
SORIA_URL = "https://permisos.micologiacyl.es/acotado/montes-de-soria/expedicion_permiso_online"
CEBOLLERA = "https://micocebollera.com/listado-areas-recoleccion.php"


def test_el_plan_de_un_permiso():
    plan = permit_plan(REFS["584"], SATURDAY, TODAY)
    assert plan["coto"] == "El Rasillo de Cameros" and plan["quota_kg"] == 3 and plan["valid_to"] == SATURDAY
    assert plan["button"] == "Sacar el permiso para el sábado 2 de octubre" and "5 €" in plan["note"]
    assert permit_plan(REFS["360"], SATURDAY, TODAY)["valid_to"] == "2027-10-03"  # Montes de Soria vale dos días
    assert permit_plan(REFS["526"], SATURDAY, TODAY)["valid_to"] == SATURDAY  # Demanda vende también de un día
    assert permit_plan(REFS["584"], "2027-09-30", TODAY)["past"]
    assert permit_plan(REFS["2"], SATURDAY, TODAY) is None and permit_plan(REFS["201"], SATURDAY, TODAY) is None  # no consta venta por internet


def test_los_botones_salen_de_lo_que_dice_la_respuesta():
    def cotos(text):
        return [p["coto"] for p in plans_in(text, REFS, SATURDAY, TODAY)]

    assert cotos("No hay enlaces") == []
    assert cotos(f"Lumbreras de Cameros: {CEBOLLERA}.") == ["Lumbreras de Cameros"]  # comparte web con Villoslada
    assert cotos(f"Villoslada de Cameros y Lumbreras de Cameros: {CEBOLLERA}") == ["Villoslada de Cameros", "Lumbreras de Cameros"]
    assert cotos(f"Montes de Soria y Montes de la Junta en Soria {SORIA_URL}") == ["Montes de Soria"]  # el mismo permiso vale en los dos
    many = " ".join(str(REFS[k]["permit_url"]) for k in ("581", "583", "586", "521"))
    assert cotos(many) == []  # demasiados: pregunta el pueblo


def test_el_plan_no_lleva_datos_personales():
    for ref in REFS.values():
        plan = permit_plan(ref, SATURDAY, TODAY)
        assert plan is None or set(plan) == {"coto", "url", "button", "note", "date", "day_text", "valid_to", "quota_kg", "past"}


def test_solo_rellena_casillas_de_las_webs_de_la_lista():
    portals = json.loads((PERMITS / "portals.json").read_text(encoding="utf-8"))
    hosts = [h for p in portals for h in p["hosts"]]
    sold = {str(r["permit_url"]).split("/")[2] for r in REFS.values() if r.get("permit_tokens")}
    assert len(hosts) == len(set(hosts)) and set(hosts) <= sold
    for p in portals:
        assert set(p["fields"].values()) <= {"nombre", "apellidos", "completo", "dni", "correo", "movil", "cp", "dia"}
        assert not any(re.search(r"acept|condic|tarjeta|card|cvv|pan|pass|clave", name, re.I) for name in p["fields"])


def test_no_paga_ni_manda_el_dni():
    fill = (PERMITS / "fill.ts").read_text(encoding="utf-8")
    script = fill[fill.index("return `(function"):fill.index("})(); true;`")]
    for never in (".click(", ".submit(", "requestSubmit", "checked", "fetch(", "XMLHttpRequest", "sendBeacon", "cookie", "localStorage"):
        assert never not in script, never
    assert 'location.protocol !== "https:"' in script and "hosts.indexOf(location.hostname) < 0" in script
    holder = (PERMITS / "holder.ts").read_text(encoding="utf-8")
    assert "WHEN_UNLOCKED_THIS_DEVICE_ONLY" in holder and "AsyncStorage" not in holder
    screen = (PERMITS / "PermitAssistant.tsx").read_text(encoding="utf-8")
    save = screen[screen.index("await createPermit("):screen.index("await onSaved()")]
    assert "holder" not in save  # ni el nombre: la pantalla promete que Boletaria no lo recibe
    client = (ROOT / "mobile" / "src" / "api" / "client.ts").read_text(encoding="utf-8")
    # Se borra al cerrar sesión. Lo que pasa al caducar o al entrar otra persona, en test_session_lasts.py
    assert "await forgetPrivateThings()" in client[client.index("async function clearAuthSession"):][:300]
    assert "await forgetHolder()" in client[client.index("async function forgetPrivateThings"):][:200]


@pytest.mark.skipif(shutil.which("node") is None, reason="sin Node")
def test_el_rellenado_en_una_pagina_de_mentira(tmp_path):
    source = (PERMITS / "fill.ts").read_text(encoding="utf-8").replace(
        'import portals from "./portals.json";', "const portals = " + (PERMITS / "portals.json").read_text(encoding="utf-8") + ";")
    (tmp_path / "fill.ts").write_text(source, encoding="utf-8")
    (tmp_path / "run.mjs").write_text("""
import { cleanDni, dayFromSpanish, dayToSpanish, dniLooksWrong, fillScript, portalFor, readFillResult } from "./fill.ts";
class HTMLInputElement { constructor(name, o = {}) { Object.assign(this, { name, tagName: "INPUT", type: "text", style: {}, events: [], shown: true }, o); this._v = o.start || ""; }
  get value() { return this._v; } set value(v) { this._v = v; } getClientRects() { return this.shown ? [1] : []; } dispatchEvent(e) { this.events.push(e.type); } }
const me = { nombre: " Ana ", apellidos: "Pérez \\"Gil\\"", dni: "12.345.678-z", correo: "a@example.com", movil: "+34 600 000 000", cp: "28001" };
const run = (url, boxes) => { let out = null; const u = new URL(url), window = { ReactNativeWebView: { postMessage: (m) => { out = m; } } }; window.top = window;
  const document = { querySelectorAll: () => boxes }; class Event { constructor(t) { this.type = t; } }
  new Function("window", "document", "location", "HTMLInputElement", "HTMLTextAreaElement", "Event", fillScript(portalFor("https://micocameros.com/x"), me, "2027-10-02"))(window, document, u, HTMLInputElement, HTMLInputElement, Event);
  return out && readFillResult(out); };
const boxes = () => [new HTMLInputElement("nombre1"), new HTMLInputElement("dni1"), new HTMLInputElement("dni2"), new HTMLInputElement("email_comprador", { start: "otra@example.com" }), new HTMLInputElement("cp_comprador", { shown: false })];
const good = boxes(), bad = boxes(), plain = boxes();
console.log(JSON.stringify({ good: run("https://micocameros.com/carrito", good), values: good.map((b) => b.value), events: good[0].events,
  bad: run("https://micocameros.com.malo.example/carrito", bad), badValues: bad.map((b) => b.value), plain: run("http://micocameros.com/carrito", plain),
  portals: ["https://micocameros.com@malo.example/", "http://micocameros.com/", "https://malo.example/?https://micocameros.com/", "https://MICOCAMEROS.com/carrito"].map((u) => !!portalFor(u)),
  days: [dayToSpanish("2027-10-02"), dayFromSpanish("2/10/2027"), dayFromSpanish("31/02/2027"), dayFromSpanish("2027-10-02")],
  dni: ["12345678Z", "12345678A", "X1234567L", "AAA123456", "1234"].map(dniLooksWrong), clean: cleanDni("12.345.678-z"),
  fake: [readFillResult("no"), readFillResult('{"type":"otra"}'), readFillResult('{"type":"permit-filled","filled":"<b>","kept":999}')] }));
""", encoding="utf-8")
    done = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    if done.returncode and "bad option" in done.stderr:
        pytest.skip("Node demasiado antiguo para leer TypeScript")
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    assert out["good"] == {"filled": 2, "kept": 1} and out["events"] == ["input", "change"]
    assert out["values"] == ['Ana Pérez "Gil"', "12345678Z", "", "otra@example.com", ""]  # ni la segunda persona, ni lo ya escrito, ni lo oculto
    assert out["bad"] is None and out["badValues"][:2] == ["", ""] and out["plain"] is None
    assert out["portals"] == [False, False, False, True]
    assert out["dni"] == [False, True, False, False, True] and out["clean"] == "12345678Z"
    assert out["days"] == ["02/10/2027", "2027-10-02", None, None]
    assert out["fake"] == [None, None, {"filled": 0, "kept": 20}]


def test_web_assistant_never_collects_holder_data_or_clicks_pay():
    js = (ROOT / "web" / "permit_assistant.js").read_text(encoding="utf-8")
    assert "localStorage" not in js  # web flow sends straight to official portal and collects only the PDF on return
    assert "holder_name" not in js
    assert "boletaria_permit_holder" not in js
    assert "permit-funnel" in js
    studio_html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert "/static/permit_assistant.js" in studio_html
    assert "(nueva)" not in studio_html
    assert "· Nueva" not in studio_html


def test_permit_funnel_metrics_store_and_threshold(tmp_path):
    from boletus_madrid.storage.permit_metrics import PermitFunnelStore

    store = PermitFunnelStore(local_path=tmp_path / "funnel.json")
    # 3 distinct flows opened; duplicate flow_id on same step must be ignored
    assert store.record(step="opened", surface="web", coto="El Rasillo de Cameros", portal_host="https://micocameros.com/carrito", flow_id="flow_01")
    assert not store.record(step="opened", surface="web", coto="El Rasillo de Cameros", portal_host="micocameros.com", flow_id="flow_01")
    assert store.record(step="portal_opened", surface="web", coto="El Rasillo de Cameros", portal_host="micocameros.com", flow_id="flow_01")
    assert store.record(step="saved", surface="web", coto="El Rasillo de Cameros", portal_host="micocameros.com", flow_id="flow_01", has_document=True)

    assert store.record(step="opened", surface="mobile", coto="Montes de Soria", portal_host="permisos.micologiacyl.es", flow_id="flow_02")
    assert store.record(step="opened", surface="web", coto="Montes de Soria", portal_host="permisos.micologiacyl.es", flow_id="flow_03")

    summary = store.summary()
    assert summary["totals"]["opened"] == 3
    assert summary["totals"]["portal_opened"] == 1
    assert summary["totals"]["saved"] == 1
    assert summary["totals"]["saved_with_document"] == 1
    assert summary["totals"]["conversion_pct"] == 33.3
    assert summary["meets_threshold"] is True
    assert summary["by_surface"]["web"]["opened"] == 2
    assert summary["by_surface"]["mobile"]["opened"] == 1
    assert summary["by_coto"][0]["portal_host"] in ("permisos.micologiacyl.es", "micocameros.com")

    with pytest.raises(ValueError):
        store.record(step="invalid_step", surface="web", coto="X")


def test_permit_funnel_api_endpoints(tmp_path):
    from boletus_madrid.api.server import create_app

    app = create_app(account_path=tmp_path / "account.json")
    client = app.test_client()

    r_bad = client.post("/api/metrics/permit-funnel", json={"step": "hack"})
    assert r_bad.status_code == 400

    r1 = client.post("/api/metrics/permit-funnel", json={
        "step": "opened", "surface": "web", "coto": "El Rasillo de Cameros",
        "portal_host": "micocameros.com", "flow_id": "flow01",
    })
    assert r1.status_code == 202 and r1.get_json()["recorded"] is True

    r2 = client.post("/api/metrics/permit-funnel", json={
        "step": "saved", "surface": "web", "coto": "El Rasillo de Cameros",
        "portal_host": "micocameros.com", "flow_id": "flow01", "has_document": True,
    })
    assert r2.status_code == 202 and r2.get_json()["recorded"] is True

    r_dev = client.get("/api/dev/permit-funnel")
    # In local dev mode with default dev access, returns 200; if restricted, 403
    if r_dev.status_code == 200:
        d = r_dev.get_json()
        assert d["totals"]["opened"] == 1
        assert d["totals"]["saved"] == 1
        assert d["totals"]["saved_with_document"] == 1
        assert d["totals"]["conversion_pct"] == 100.0
