"""Avisos de los permisos: los pone el propio teléfono. La etiqueta de la cartera dice lo mismo en la web y en el móvil."""
from __future__ import annotations

from datetime import date
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from boletus_madrid.recolector import permits as permit_talk

ROOT = Path(__file__).resolve().parents[1]
PERMITS = ROOT / "mobile" / "src" / "permits"


def _node(tmp_path, script):
    if shutil.which("node") is None:
        pytest.skip("sin Node")
    (tmp_path / "run.mjs").write_text(script, encoding="utf-8")
    done = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "run.mjs"], cwd=tmp_path, capture_output=True,
                          text=True, timeout=60, env={**os.environ, "TZ": "Europe/Madrid"})
    if done.returncode and "bad option" in done.stderr:
        pytest.skip("Node demasiado antiguo para leer TypeScript")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _permit(pid, first, last, **extra):
    return {"id": pid, "coto_name": f"Coto {pid}", "valid_from": first, "valid_to": last, **extra}


def test_que_avisa_y_cuando(tmp_path):
    shutil.copy(PERMITS / "reminders.ts", tmp_path)
    permits = [
        _permit("dia", "2027-10-09", "2027-10-09"), _permit("dos", "2027-10-16", "2027-10-17"), _permit("temporada", "2027-09-01", "2027-10-31"),
        _permit("muestra", "2027-10-09", "2027-10-09", is_demo=True), _permit("viejo", "2026-10-09", "2026-10-09"),
        _permit("sinfecha", "2027-10-09", ""), _permit("raro", "2027-10-09", "2027-02-31"),
    ]
    out = _node(tmp_path, f"""
import {{ permitReminders }} from "./reminders.ts";
const list = {json.dumps(permits)}, say = (now, l = list) => permitReminders(l, now).map((r) => [r.id, r.at.toLocaleString("sv-SE"), r.title, r.body]);
console.log(JSON.stringify({{ all: say(new Date(2027, 9, 1, 10)), late: say(new Date(2027, 9, 8, 20), [list[0]]),
  many: permitReminders(Array.from({{ length: 80 }}, (_, i) => ({{ ...list[0], id: i }})), new Date(2027, 9, 1)).length }}));""")
    assert [r[:2] for r in out["all"]] == [
        ["permiso-dia-antes", "2027-10-08 19:00:00"], ["permiso-dos-antes", "2027-10-15 19:00:00"], ["permiso-dos-ultimo", "2027-10-17 08:00:00"],
        ["permiso-temporada-semana", "2027-10-24 10:00:00"], ["permiso-temporada-ultimo", "2027-10-31 08:00:00"]]  # ese día cambia la hora
    assert out["all"][0][2:] == ["Mañana tienes permiso", "Coto dia. Vale solo el sábado 9 de octubre. Lleva el original y el DNI."]
    assert out["all"][3][2:] == ["Tu permiso caduca en una semana", "Coto temporada. Vale hasta el domingo 31 de octubre."]
    assert out["late"] == [] and out["many"] == 30


def test_la_etiqueta_es_la_misma_en_la_web_y_en_el_movil(tmp_path):
    shutil.copy(PERMITS / "reminders.ts", tmp_path)
    page = (ROOT / "web" / "cuenta.html").read_text(encoding="utf-8")
    web = page[page.index("      function fmtDate(iso)"):page.index("      let pendingAttachPermitId")]
    cases = [_permit(str(i), first, last) for i, (first, last) in enumerate([
        ("2027-10-01", "2027-10-08"), ("2027-10-01", "2027-10-09"), ("2027-10-01", "2027-10-10"), ("2027-10-01", "2027-10-16"),
        ("2027-10-01", "2027-10-17"), ("2027-10-10", "2027-10-10"), ("2027-10-20", "2027-10-20"), ("", "2027-10-09"), ("2027-10-01", "")])]
    out = _node(tmp_path, f"""
import {{ permitStatus as phone }} from "./reminders.ts";
const at = new Date(2027, 9, 9, 0, 30), cases = {json.dumps([*cases, _permit("m", "", "", is_demo=True)])};
class Fixed extends Date {{ constructor(...a) {{ if (a.length) super(...a); else super(at); }} }}
const web = new Function("Date", {json.dumps(web)} + "; return permitStatus;")(Fixed);
console.log(JSON.stringify(cases.map((p) => [web(p).label, phone(p, at).label, web(p).cls, phone(p, at).tone])));""")
    assert [r[0] for r in out] == ["Caducado", "Hoy es el último día", "Caduca mañana", "Caduca en 7 días", "Vigente", "Empieza mañana",
                                   "Empieza el 20/10/2027", "Hoy es el último día", "Vigente", "Muestra"]
    assert [r[1] for r in out if "20" not in r[1]] == [r[0] for r in out if "20/10" not in r[0]] and out[6][1] == "Empieza el miércoles 20 de octubre"
    assert {(r[2], r[3]) for r in out} == {("caducado", "expired"), ("pronto", "soon"), ("vigente", "valid"), ("muestra", "demo")}


def test_el_telefono_rehace_los_suyos_y_respeta_el_interruptor(tmp_path):
    shutil.copy(PERMITS / "reminders.ts", tmp_path)
    source = (PERMITS / "notices.ts").read_text(encoding="utf-8")
    for old, new in (('import AsyncStorage from "@react-native-async-storage/async-storage";\n', "const { AsyncStorage, require } = (globalThis as any).mocks;\n"),
                     ('import { Platform } from "react-native";\n', 'const Platform = { OS: "android" };\n'), ('"./reminders"', '"./reminders.ts"')):
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    (tmp_path / "notices.ts").write_text(source, encoding="utf-8")
    permit = _permit("a", "2999-10-09", "2999-10-10")
    out = _node(tmp_path, f"""
let box = [{{ identifier: "otro" }}, {{ identifier: "permiso-viejo-antes" }}], prefs = null, granted = true, asked = 0;
const wait = () => new Promise((r) => setTimeout(r, 2));
globalThis.mocks = {{ AsyncStorage: {{ getItem: async () => prefs }}, require: () => ({{
  setNotificationHandler() {{}}, AndroidImportance: {{ DEFAULT: 3 }}, SchedulableTriggerInputTypes: {{ DATE: "date" }}, setNotificationChannelAsync: wait,
  getAllScheduledNotificationsAsync: async () => {{ await wait(); return [...box]; }}, getPermissionsAsync: async () => ({{ granted, canAskAgain: true }}),
  requestPermissionsAsync: async () => {{ asked += 1; return {{ granted: true }}; }},
  cancelScheduledNotificationAsync: async (id) => {{ await wait(); box = box.filter((n) => n.identifier !== id); }},
  scheduleNotificationAsync: async (n) => {{ await wait(); box.push(n); }} }}) }};
const m = await import("./notices.ts"), ids = () => box.map((n) => n.identifier).sort(), out = {{}};
await Promise.all([m.refreshPermitNotices([{json.dumps(permit)}]), m.refreshPermitNotices(), m.refreshPermitNotices()]); out.on = ids();
prefs = '{{"notifPermits":false}}'; out.askOff = await m.askForPermitNotices(); await m.refreshPermitNotices(); out.off = ids();
prefs = '{{"notifPermits":true}}'; granted = false; await m.refreshPermitNotices(); out.denied = ids(); out.ask = await m.askForPermitNotices();
granted = true; await m.refreshPermitNotices(); out.again = ids().length; await m.refreshPermitNotices([]); out.empty = ids(); out.asked = asked;
console.log(JSON.stringify(out));""")
    assert out["on"] == ["otro", "permiso-a-antes", "permiso-a-ultimo"]  # sin repetidos, y sin tocar lo que no es suyo
    assert out["off"] == out["denied"] == out["empty"] == ["otro"] and out["again"] == 3
    assert out["askOff"] is False and out["ask"] is True and out["asked"] == 1


def test_el_chat_dice_cuando_caduca():
    def life(last):
        return permit_talk._lifetime({"valid_from": "2027-10-01", "valid_to": last}, date(2027, 10, 9))

    assert "hoy es el último día" in life("2027-10-09") and "caduca mañana" in life("2027-10-10")
    assert "quedan 5 días" in life("2027-10-14") and "caducó" in life("2027-10-08")


def test_los_avisos_no_salen_del_telefono():
    source = (PERMITS / "notices.ts").read_text(encoding="utf-8")
    assert "fetch(" not in source and "PushToken" not in source and "api/" not in source
    settings = (ROOT / "mobile" / "src" / "screens" / "SettingsScreen.tsx").read_text(encoding="utf-8")
    assert 'key === "notifPermits" ? switchPermitNotices' in settings
