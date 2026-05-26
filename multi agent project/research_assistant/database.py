from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

from .models import ResearchReport, Source


class ResearchDatabase:
    def __init__(self, path: str):
        self.path = path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _initialize(self) -> None:
        # Safe to call even when parent is "." — exist_ok=True makes it a no-op
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    title TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def save_report(self, report: ResearchReport) -> int:
        payload = json.dumps(asdict(report), ensure_ascii=True)
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO reports (topic, title, payload) VALUES (?, ?, ?)",
                (report.topic, report.title, payload),
            )
            return int(cursor.lastrowid)

    def list_reports(self, limit: int = 20) -> list[dict]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, topic, title, created_at FROM reports ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_report(self, report_id: int) -> ResearchReport | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            return None
        payload = json.loads(row[0])
        payload["sources"] = [Source(**source) for source in payload.get("sources", [])]
        payload["further_reading"] = [Source(**source) for source in payload.get("further_reading", [])]
        # claims_matrix is stored as list[dict] — keep it consistent, no conversion needed
        payload["claims_matrix"] = payload.get("claims_matrix", [])
        return ResearchReport(**payload)
