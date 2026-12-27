"""Local SQLite prediction history with parameterized queries."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3


class HistoryStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                    city TEXT NOT NULL, locality TEXT NOT NULL,
                    furnishing TEXT NOT NULL, bhk INTEGER NOT NULL,
                    size REAL NOT NULL, bathrooms INTEGER NOT NULL,
                    estimated_rent REAL NOT NULL, model_version TEXT NOT NULL
                )
            """)

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def insert(self, inputs: dict, estimate: float, version: str):
        with self.connection() as conn:
            cur = conn.execute("""
                INSERT INTO predictions
                (city, locality, furnishing, bhk, size, bathrooms, estimated_rent, model_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (inputs["city"], inputs["locality"], inputs["furnishing"],
                  inputs["bhk"], inputs["size"], inputs["bathrooms"], estimate, version))
            return dict(conn.execute("SELECT * FROM predictions WHERE id = ?", (cur.lastrowid,)).fetchone())

    def list(self, limit=100, offset=0):
        with self.connection() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT * FROM predictions ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
            )]

    def count(self):
        with self.connection() as conn:
            return conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]

    def delete(self, prediction_id: int):
        with self.connection() as conn:
            return conn.execute("DELETE FROM predictions WHERE id = ?", (prediction_id,)).rowcount > 0
