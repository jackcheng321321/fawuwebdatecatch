from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def init_schema(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS crawl_runs (
                    run_id TEXT PRIMARY KEY,
                    trigger_source TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    summary_json TEXT,
                    error_message TEXT
                );

                CREATE TABLE IF NOT EXISTS crawl_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    site_name TEXT NOT NULL,
                    detail_url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    published_at TEXT NOT NULL,
                    title_matched INTEGER NOT NULL,
                    ai_relevance_score INTEGER NOT NULL,
                    ai_relevance_level TEXT NOT NULL,
                    ai_summary TEXT NOT NULL,
                    reasoning_brief TEXT NOT NULL,
                    should_push INTEGER NOT NULL,
                    push_status TEXT NOT NULL,
                    raw_source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS push_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    detail_url TEXT NOT NULL,
                    push_date TEXT NOT NULL,
                    site_name TEXT NOT NULL,
                    feishu_message_id TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE(detail_url, push_date)
                );
                """
            )
            connection.commit()


class Repository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_run(self, run_id: str, trigger_source: str, scope: str) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO crawl_runs (run_id, trigger_source, scope, status, started_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (run_id, trigger_source, scope, "running", datetime.now(timezone.utc).isoformat()),
            )
            connection.commit()

    def finish_run(self, run_id: str, status: str, summary: dict[str, Any], error_message: str | None = None) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                UPDATE crawl_runs
                SET status = ?, finished_at = ?, summary_json = ?, error_message = ?
                WHERE run_id = ?
                """,
                (
                    status,
                    datetime.now(timezone.utc).isoformat(),
                    json.dumps(summary, ensure_ascii=False),
                    error_message,
                    run_id,
                ),
            )
            connection.commit()

    def insert_item(self, item: dict[str, Any]) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO crawl_items (
                    run_id, site_name, detail_url, title, published_at,
                    title_matched, ai_relevance_score, ai_relevance_level,
                    ai_summary, reasoning_brief, should_push, push_status,
                    raw_source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["run_id"],
                    item["site_name"],
                    item["detail_url"],
                    item["title"],
                    item["published_at"],
                    1 if item["title_matched"] else 0,
                    item["ai_relevance_score"],
                    item["ai_relevance_level"],
                    item["ai_summary"],
                    item["reasoning_brief"],
                    1 if item["should_push"] else 0,
                    item["push_status"],
                    item["raw_source"],
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            connection.commit()

    def has_pushed_today(self, detail_url: str, push_date: str) -> bool:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM push_records WHERE detail_url = ? AND push_date = ?",
                (detail_url, push_date),
            ).fetchone()
            return row is not None

    def record_push(self, detail_url: str, push_date: str, site_name: str, feishu_message_id: str = "") -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO push_records (detail_url, push_date, site_name, feishu_message_id, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (detail_url, push_date, site_name, feishu_message_id, datetime.now(timezone.utc).isoformat()),
            )
            connection.commit()

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self.database.connect() as connection:
            run_row = connection.execute(
                "SELECT * FROM crawl_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if run_row is None:
                return None
            item_rows = connection.execute(
                "SELECT * FROM crawl_items WHERE run_id = ? ORDER BY id ASC",
                (run_id,),
            ).fetchall()
            summary = json.loads(run_row["summary_json"]) if run_row["summary_json"] else {}
            return {
                "run_id": run_row["run_id"],
                "status": run_row["status"],
                "trigger_source": run_row["trigger_source"],
                "scope": run_row["scope"],
                "started_at": run_row["started_at"],
                "finished_at": run_row["finished_at"],
                "summary": summary,
                "items": [dict(row) for row in item_rows],
            }
