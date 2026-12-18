"""SQLite persistence store for private user Boletus GPS findings & outings."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional

from ..config import DATA_DIR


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
        return {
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
        }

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
        return {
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
        }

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
