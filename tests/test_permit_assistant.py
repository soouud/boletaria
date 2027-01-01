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
    assert "await forgetHolder()" in client[client.index("async function clearAuthSession"):][:300]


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
