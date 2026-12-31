"""SQLite persistence store for private user Boletus GPS findings & outings."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sqlite3
from typing import Any, Dict, Iterator, List, Optional

from ..config import DATA_DIR
from ..storage.supabase_data import SupabaseRest, is_uuid


# «Guardar setal», in the web and in the phone, sends one of these notes. It marks a place of the user's, which goes up
# on their map, but it does not say that there are mushrooms now: only a finding or a diary entry says that.
SPOT_NOTES = ("Setal guardado en Boletáculo Privado", "Setal privado (app móvil)")
_NO_DAY = "1900-01-01"

_ENGINE_STORE = object()  # outside a web request the engine reads its own store (tests, local scripts)
_active: ContextVar[Any] = ContextVar("active_findings", default=_ENGINE_STORE)


@contextmanager
def use_findings(records: Optional[List[Dict[str, Any]]]) -> Iterator[None]:
    """Whose findings adjust the maps computed inside this block. None = nobody's: the map every user shares."""
    token = _active.set(records or [])
    try:
        yield
    finally:
        _active.reset(token)


def set_findings(records: Optional[List[Dict[str, Any]]]) -> None:
    """Same as `use_findings`, for the rest of the current web request."""
    _active.set(records or [])


def reset_findings() -> None:
    _active.set(_ENGINE_STORE)


def active_findings(species: str, store: Optional["FindingsStore"]) -> List[Dict[str, Any]]:
    records = _active.get()
    if records is _ENGINE_STORE:
        records = store.list_findings(species=species) if store is not None else []
    # Without a recent day, a marked spot keeps its place and does not count as a flush under way
    return [{**r, "date": _NO_DAY} if r.get("spot") else r for r in records if r["species"] == species]


def findings_key(records: List[Dict[str, Any]]) -> Optional[str]:
    """Cache key made of the findings themselves, never of a user name.

    A cached map can only be reused by someone with exactly the same findings, so it can never reveal
    someone else's, and it stops being used the moment a finding is added or removed.
    """
    if not records:
        return None
    rows = sorted((r["species"], r["lon"], r["lat"], r["date"], bool(r["found"])) for r in records)
    return hashlib.sha256(repr(rows).encode("utf-8")).hexdigest()


def _with_spot(record: Dict[str, Any]) -> Dict[str, Any]:
    return {**record, "spot": record["found"] and record["notes"] in SPOT_NOTES}


def findings_version(user_id: str, records: List[Dict[str, Any]]) -> str:
    """Short tag for map URLs. It carries no coordinates, not even hashed: URLs end up in logs."""
    if not records:
        return ""
    rows = sorted((int(r["id"]), r["species"]) for r in records)
    return hashlib.sha256(repr((user_id, rows)).encode("utf-8")).hexdigest()[:16]


class FindingsStore:
    """Thread-safe lightweight SQLite store for user presence/absence GPS records."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or (DATA_DIR / "findings.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS findings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    species TEXT NOT NULL,
                    found INTEGER NOT NULL CHECK (found IN (0, 1)),
                    lon REAL NOT NULL,
                    lat REAL NOT NULL,
                    date TEXT NOT NULL,
                    notes TEXT DEFAULT '',
                    kg REAL DEFAULT NULL,
                    created_at TEXT NOT NULL,
                    user_id TEXT NOT NULL DEFAULT 'default'
                )
                """
            )
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(findings)").fetchall()}
            if "kg" not in cols:
                conn.execute("ALTER TABLE findings ADD COLUMN kg REAL DEFAULT NULL")
            if "user_id" not in cols:
                conn.execute("ALTER TABLE findings ADD COLUMN user_id TEXT NOT NULL DEFAULT 'default'")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_findings_user_date ON findings(user_id, date DESC, id DESC)"
            )
            conn.commit()

    @staticmethod
    def _norm_user_id(user_id: Optional[str]) -> str:
        clean = str(user_id or "default").strip()
        return clean or "default"

    @staticmethod
    def _row_to_dict(r: sqlite3.Row) -> Dict[str, Any]:
        return _with_spot({
            "id": int(r["id"]),
            "species": str(r["species"]),
            "found": bool(r["found"]),
            "lon": round(float(r["lon"]), 5),
            "lat": round(float(r["lat"]), 5),
            "date": str(r["date"]),
            "notes": str(r["notes"] or ""),
            "kg": (round(float(r["kg"]), 2) if r["kg"] is not None else None),
            "created_at": str(r["created_at"]),
            "user_id": str(r["user_id"] or "default"),
        })

    def add_finding(
        self,
        species: str,
        lon: float,
        lat: float,
        target_date: str,
        found: bool = True,
        notes: str = "",
        kg: Optional[float] = None,
        user_id: str = "default",
    ) -> Dict[str, Any]:
        uid = self._norm_user_id(user_id)
        clean_kg = round(float(kg), 2) if (kg is not None and float(kg) > 0.0) else None
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO findings (species, found, lon, lat, date, notes, kg, created_at, user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    species,
                    1 if found else 0,
                    float(lon),
                    float(lat),
                    target_date,
                    notes.strip(),
                    clean_kg,
                    created_at,
                    uid,
                ),
            )
            conn.commit()
            fid = int(cur.lastrowid)
        return _with_spot({
            "id": fid,
            "species": species,
            "found": bool(found),
            "lon": round(float(lon), 5),
            "lat": round(float(lat), 5),
            "date": target_date,
            "notes": notes.strip(),
            "kg": clean_kg,
            "created_at": created_at,
            "user_id": uid,
        })

    def list_findings(
        self,
        species: Optional[str] = None,
        user_id: Optional[str] = "default",
    ) -> List[Dict[str, Any]]:
        clauses: List[str] = []
        params: List[Any] = []
        if user_id is not None:
            clauses.append("user_id = ?")
            params.append(self._norm_user_id(user_id))
        if species:
            clauses.append("species = ?")
            params.append(species)

        query = "SELECT id, species, found, lon, lat, date, notes, kg, created_at, user_id FROM findings"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY date DESC, id DESC"

        with self._connect() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def count_findings(
        self,
        species: Optional[str] = None,
        user_id: Optional[str] = "default",
    ) -> int:
        clauses: List[str] = []
        params: List[Any] = []
        if user_id is not None:
            clauses.append("user_id = ?")
            params.append(self._norm_user_id(user_id))
        if species:
            clauses.append("species = ?")
            params.append(species)

        query = "SELECT COUNT(*) AS cnt FROM findings"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        with self._connect() as conn:
            row = conn.execute(query, tuple(params)).fetchone()
        return int(row["cnt"]) if row is not None else 0

    def update_finding(
        self,
        finding_id: int,
        species: Optional[str] = None,
        user_id: str = "default",
    ) -> Optional[Dict[str, Any]]:
        if not species:
            return None
        uid = self._norm_user_id(user_id)
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE findings SET species = ? WHERE id = ? AND user_id = ?",
                (str(species), int(finding_id), uid),
            )
            conn.commit()
            if cur.rowcount <= 0:
                return None
            row = conn.execute(
                """
                SELECT id, species, found, lon, lat, date, notes, kg, created_at, user_id
                FROM findings WHERE id = ? AND user_id = ?
                """,
                (int(finding_id), uid),
            ).fetchone()
            if not row:
                return None
            return self._row_to_dict(row)

    def delete_finding(self, finding_id: int, user_id: str = "default") -> bool:
        uid = self._norm_user_id(user_id)
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM findings WHERE id = ? AND user_id = ?",
                (int(finding_id), uid),
            )
            conn.commit()
            return cur.rowcount > 0

    def delete_user_findings(self, user_id: str) -> int:
        uid = self._norm_user_id(user_id)
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM findings WHERE user_id = ?", (uid,))
            conn.commit()
            return int(cur.rowcount)

    def to_geojson(
        self,
        species: Optional[str] = None,
        user_id: Optional[str] = "default",
    ) -> Dict[str, Any]:
        items = self.list_findings(species=species, user_id=user_id)
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": item,
                    "geometry": {"type": "Point", "coordinates": [item["lon"], item["lat"]]},
                }
                for item in items
            ],
        }


class SupabaseFindingsStore(FindingsStore):
    """Findings of signed-in users in `public.findings`.

    Only the anonymous "default" user, who has no account, stays on local disk.
    Every request filters by user_id: the service key skips the database's own per-user rules.
    """

    TABLE = "findings"
    COLUMNS = "num_id,species,found,lon,lat,finding_date,notes,kg,created_at,user_id"

    def __init__(self, rest: SupabaseRest, db_path: Optional[Path] = None):
        super().__init__(db_path=db_path)
        self._rest = rest

    @staticmethod
    def _to_dict(r: Dict[str, Any]) -> Dict[str, Any]:
        kg = float(r.get("kg") or 0.0)
        return _with_spot({
            "id": int(r["num_id"]),
            "species": str(r["species"]),
            "found": bool(r["found"]),
            "lon": round(float(r["lon"]), 5),
            "lat": round(float(r["lat"]), 5),
            "date": str(r["finding_date"]),
            "notes": str(r.get("notes") or ""),
            "kg": round(kg, 2) if kg > 0.0 else None,  # the column has no NULL: 0 means "not weighed"
            "created_at": str(r["created_at"]),
            "user_id": str(r["user_id"]),
        })

    def add_finding(
        self, species: str, lon: float, lat: float, target_date: str, found: bool = True, notes: str = "",
        kg: Optional[float] = None, user_id: str = "default",
    ) -> Dict[str, Any]:
        if not is_uuid(user_id):
            return super().add_finding(species, lon, lat, target_date, found, notes, kg, user_id)
        rows = self._rest.request(
            "POST", self.TABLE, {"select": self.COLUMNS}, prefer="return=representation",
            body={
                "user_id": user_id, "species": species, "found": bool(found), "lon": float(lon), "lat": float(lat),
                "finding_date": target_date, "notes": notes.strip(),
                "kg": round(float(kg), 2) if kg is not None and float(kg) > 0.0 else 0,
            },
        )
        return self._to_dict(rows[0])

    def list_findings(
        self, species: Optional[str] = None, user_id: Optional[str] = "default",
    ) -> List[Dict[str, Any]]:
        if not is_uuid(user_id):
            return super().list_findings(species, user_id)
        params = {"user_id": f"eq.{user_id}", "select": self.COLUMNS, "order": "finding_date.desc,num_id.desc"}
        if species:
            params["species"] = f"eq.{species}"
        return [self._to_dict(r) for r in self._rest.select_all(self.TABLE, params)]

    def count_findings(self, species: Optional[str] = None, user_id: Optional[str] = "default") -> int:
        if not is_uuid(user_id):
            return super().count_findings(species, user_id)
        return len(self.list_findings(species, user_id))

    def update_finding(
        self, finding_id: int, species: Optional[str] = None, user_id: str = "default",
    ) -> Optional[Dict[str, Any]]:
        if not is_uuid(user_id):
            return super().update_finding(finding_id, species, user_id)
        if not species:
            return None
        rows = self._rest.request(
            "PATCH", self.TABLE,
            {"num_id": f"eq.{int(finding_id)}", "user_id": f"eq.{user_id}", "select": self.COLUMNS},
            body={"species": str(species)}, prefer="return=representation",
        )
        return self._to_dict(rows[0]) if rows else None

    def _delete(self, params: Dict[str, str]) -> int:
        rows = self._rest.request(
            "DELETE", self.TABLE, {**params, "select": "num_id"}, prefer="return=representation",
        )
        return len(rows or [])

    def delete_finding(self, finding_id: int, user_id: str = "default") -> bool:
        if not is_uuid(user_id):
            return super().delete_finding(finding_id, user_id)
        return self._delete({"num_id": f"eq.{int(finding_id)}", "user_id": f"eq.{user_id}"}) > 0

    def delete_user_findings(self, user_id: str) -> int:
        if not is_uuid(user_id):
            return super().delete_user_findings(user_id)
        return self._delete({"user_id": f"eq.{user_id}"})
