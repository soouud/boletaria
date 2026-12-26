"""A small Supabase stand-in over HTTP: Auth admin, PostgREST and Storage, only what the server uses.

By default the tables live in memory. Set BOLETARIA_TEST_POSTGREST (REST address), BOLETARIA_TEST_PG_DSN and
BOLETARIA_TEST_POSTGREST_JWT to send table requests to a real PostgREST with the migrations of deploy/supabase.
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess
import threading
import urllib.error
from urllib.parse import parse_qsl, unquote, urlsplit
import urllib.request
from uuid import uuid4

SERVICE_KEY = "sb_secret_prueba"
UNIQUE = {
    "app_documents": [("key",)],
    "push_tokens": [("user_id", "token")],
    "calendar_watches": [("user_id", "watch_date", "zone_id", "species")],
    "daily_weather": [("zone_id", "date_iso")],
    "forecast_snapshots": [("zone_id", "issued_date", "target_date")],
    "calendar_forecast_history": [("zone_id", "species", "issued_date", "target_date")],
    "shadow_predictions": [("zone_id", "species", "issued_date", "target_date", "model_version")],
}


class FakeSupabase:
    def __init__(self):
        self.users, self.passwords, self.tables, self.files = {}, {}, {}, {}
        self.lock = threading.Lock()
        self.down = False  # simulate an outage
        self.calls = 0
        self._ids = 0
        self.upstream = os.environ.get("BOLETARIA_TEST_POSTGREST", "").rstrip("/")
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _handle(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                status, body, ctype = outer.dispatch(self.command, self.path, dict(self.headers), raw)
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _handle

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    # ------------------------------------------------------------------ routing
    def dispatch(self, method, path, headers, raw):
        if self.down:
            return 503, b"upstream down", "text/plain"
        if headers.get("Apikey") != SERVICE_KEY and headers.get("apikey") != SERVICE_KEY:
            return 401, b'{"message":"No API key"}', "application/json"
        url = urlsplit(path)
        params = dict(parse_qsl(url.query))
        if url.path.startswith("/storage/v1/object"):
            return self._storage(method, unquote(url.path[len("/storage/v1/object/"):]), headers, raw)
        if url.path.startswith("/rest/v1/"):
            self.calls += 1
            if self.upstream:
                return self._proxy(method, path[len("/rest/v1"):], headers, raw)
            with self.lock:
                status, body = self._rest(
                    method, url.path[len("/rest/v1/"):], params, headers.get("Prefer", ""), json.loads(raw or b"null"))
        else:
            status, body = self._auth(method, url.path, json.loads(raw or b"null"))
        return status, json.dumps(body).encode() if body is not None else b"", "application/json"

    # ------------------------------------------------------------------ auth
    def _auth(self, method, path, body):
        if path == "/auth/v1/token":
            for user in self.users.values():
                if user["email"] == body["email"] and self.passwords[user["id"]] == body["password"]:
                    return 200, {"access_token": "x", "user": user}
            return 400, {"error": "invalid_grant"}
        if path == "/auth/v1/admin/users" and method == "POST":
            if any(u["email"] == body["email"] for u in self.users.values()):
                return 422, {"error_code": "email_exists"}
            uid = str(uuid4())
            self.users[uid] = {"id": uid, "email": body["email"], "user_metadata": body.get("user_metadata") or {}}
            self.passwords[uid] = body["password"]
            self._sql(f"INSERT INTO auth.users(id, email) VALUES ('{uid}', 'x')")
            return 200, self.users[uid]
        uid = path.rsplit("/", 1)[-1]
        if uid not in self.users:
            return 404, {"error_code": "user_not_found"}
        if method == "DELETE":
            del self.users[uid]
            for name, rows in self.tables.items():
                self.tables[name] = [r for r in rows if r.get("user_id") != uid]  # ON DELETE CASCADE
            self._sql(f"DELETE FROM auth.users WHERE id = '{uid}'")
            return 200, {}
        return 200, self.users[uid]

    def _sql(self, statement):
        if self.upstream:
            subprocess.run(
                ["psql", os.environ["BOLETARIA_TEST_PG_DSN"], "-qc", statement], check=True, capture_output=True)

    # ------------------------------------------------------------------ tables
    def _proxy(self, method, path, headers, raw):
        fwd = {k: v for k, v in headers.items() if k.lower() in ("content-type", "accept", "prefer")}
        fwd["Authorization"] = "Bearer " + os.environ["BOLETARIA_TEST_POSTGREST_JWT"]
        req = urllib.request.Request(self.upstream + path, data=raw or None, method=method, headers=fwd)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, resp.read(), "application/json"
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read(), "application/json"

    @staticmethod
    def _matches(row, params):
        for col, cond in params.items():
            if col in ("select", "order", "limit", "offset", "on_conflict"):
                continue
            if col == "and":
                for part in cond.strip("()").split(","):
                    name, op, value = part.split(".", 2)
                    val = str(row.get(name, ""))
                    if op == "gte" and not (val >= value):
                        return False
                    elif op == "lte" and not (val <= value):
                        return False
                    elif op == "gt" and not (val > value):
                        return False
                    elif op == "lt" and not (val < value):
                        return False
                    elif op == "eq" and val != value:
                        return False
            elif cond.startswith("eq."):
                if str(row.get(col)) != cond[3:]:
                    return False
            elif cond.startswith("gte."):
                if str(row.get(col, "")) < cond[4:]:
                    return False
            elif cond.startswith("lte."):
                if str(row.get(col, "")) > cond[4:]:
                    return False
            elif cond.startswith("gt."):
                if str(row.get(col, "")) <= cond[3:]:
                    return False
            elif cond.startswith("lt."):
                if str(row.get(col, "")) >= cond[3:]:
                    return False
            elif cond.startswith("in.(") and cond.endswith(")"):
                allowed = {x.strip().strip('"') for x in cond[4:-1].split(",") if x.strip()}
                if str(row.get(col, "")) not in allowed:
                    return False
            elif str(row.get(col)) != cond[len("eq."):]:
                return False
        return True

    def _rest(self, method, table, params, prefer, body):
        rows = self.tables.setdefault(table, [])
        hits = [r for r in rows if self._matches(r, params)]
        if method == "GET":
            for part in reversed((params.get("order") or "").split(",")):
                if part:
                    col, _, way = part.partition(".")
                    hits.sort(key=lambda r: r[col], reverse=way == "desc")
            start = int(params.get("offset", 0))
            return 200, hits[start:start + min(1000, int(params.get("limit", 1000)))]
        if method == "POST":
            items = body if isinstance(body, list) else [body]
            conflict_cols = []
            if params.get("on_conflict"):
                conflict_cols.append(tuple(c.strip() for c in params["on_conflict"].split(",") if c.strip()))
            conflict_cols.extend(UNIQUE.get(table, []))
            out_rows = []
            any_created = False
            for item in items:
                uid = item.get("user_id")
                if uid is not None and uid not in self.users:
                    return 409, {"code": "23503"}
                matched = None
                for cols in conflict_cols:
                    same = next((r for r in rows if all(r.get(c) == item.get(c) for c in cols)), None)
                    if same is not None:
                        matched = same
                        break
                if matched is not None:
                    if "merge-duplicates" not in prefer:
                        return 409, {"code": "23505"}
                    matched.update(item)
                    out_rows.append(dict(matched))
                else:
                    self._ids += 1
                    row = {"num_id": self._ids, "created_at": "2026-12-22T00:00:00+00:00",
                           "updated_at": "2026-12-22T00:00:00+00:00", **item}
                    rows.append(row)
                    out_rows.append(dict(row))
                    any_created = True
            status = 201 if any_created else 200
            return status, out_rows if "representation" in prefer else None
        if method == "PATCH":
            for r in hits:
                r.update(body)
            return 200, [dict(r) for r in hits]
        self.tables[table] = [r for r in rows if r not in hits]
        return 200, hits if "representation" in prefer else None

    # ------------------------------------------------------------------ files
    def _storage(self, method, key, headers, raw):
        js = "application/json"
        if key.startswith("list/"):
            prefix = json.loads(raw)["prefix"] + "/"
            names = {}
            for full in self.files:
                path = full.split("/", 1)[1]
                if path.startswith(prefix):
                    name, sep, _ = path[len(prefix):].partition("/")
                    names[name] = None if sep else "id"
            return 200, json.dumps([{"name": n, "id": i} for n, i in sorted(names.items())]).encode(), js
        if method == "POST":
            self.files[key] = (raw, headers.get("Content-Type", ""))
            return 200, b"{}", js
        if key not in self.files:
            return 400, b'{"statusCode":"404","error":"not_found","message":"Object not found"}', js
        if method == "DELETE":
            del self.files[key]
            return 200, b"{}", js
        return 200, self.files[key][0], self.files[key][1]
