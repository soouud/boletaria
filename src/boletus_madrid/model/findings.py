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
                    created_at TEXT NOT NULL
                )
                """
            )
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(findings)").fetchall()}
            if "kg" not in cols:
                conn.execute("ALTER TABLE findings ADD COLUMN kg REAL DEFAULT NULL")
            conn.commit()

    def add_finding(
        self,
        species: str,
        lon: float,
        lat: float,
        target_date: str,
        found: bool = True,
        notes: str = "",
        kg: Optional[float] = None,
    ) -> Dict[str, Any]:
        clean_kg = round(float(kg), 2) if (kg is not None and float(kg) > 0.0) else None
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO findings (species, found, lon, lat, date, notes, kg, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (species, 1 if found else 0, float(lon), float(lat), target_date, notes.strip(), clean_kg, created_at),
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
        }

    def list_findings(self, species: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "SELECT id, species, found, lon, lat, date, notes, kg, created_at FROM findings"
        params: tuple = ()
        if species:
            query += " WHERE species = ?"
            params = (species,)
        query += " ORDER BY date DESC, id DESC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": int(r["id"]),
                "species": str(r["species"]),
                "found": bool(r["found"]),
                "lon": round(float(r["lon"]), 5),
                "lat": round(float(r["lat"]), 5),
                "date": str(r["date"]),
                "notes": str(r["notes"] or ""),
                "kg": (round(float(r["kg"]), 2) if r["kg"] is not None else None),
                "created_at": str(r["created_at"]),
            }
            for r in rows
        ]

    def update_finding(self, finding_id: int, species: Optional[str] = None) -> Optional[Dict[str, Any]]:
        if not species:
            return None
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE findings SET species = ? WHERE id = ?",
                (str(species), int(finding_id)),
            )
            conn.commit()
            if cur.rowcount <= 0:
                return None
            row = conn.execute(
                "SELECT id, species, found, lon, lat, date, notes, kg, created_at FROM findings WHERE id = ?",
                (int(finding_id),),
            ).fetchone()
            if not row:
                return None
            return {
                "id": int(row["id"]),
                "species": str(row["species"]),
                "found": bool(row["found"]),
                "lon": round(float(row["lon"]), 5),
                "lat": round(float(row["lat"]), 5),
                "date": str(row["date"]),
                "notes": str(row["notes"] or ""),
                "kg": (round(float(row["kg"]), 2) if row["kg"] is not None else None),
                "created_at": str(row["created_at"]),
            }

    def delete_finding(self, finding_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM findings WHERE id = ?", (int(finding_id),))
            conn.commit()
            return cur.rowcount > 0

    def to_geojson(self, species: Optional[str] = None) -> Dict[str, Any]:
        items = self.list_findings(species=species)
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
