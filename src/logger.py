import sqlite3
import json
from pathlib import Path
from datetime import datetime
from dataclasses import asdict
from typing import Optional


class TranscriptionLogger:
    """SQLite logger for all LLM/CNN engine calls.

    Tracks per-call metrics: model_version, latency, tokens, cost, before/after text.
    Essential for dissertation methodology and reproducibility.
    """

    def __init__(self, db_path: str = "data/transcription_log.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS engine_calls (
                    call_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    engine_id TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    prompt_version TEXT,
                    line_id TEXT,
                    file_id TEXT,
                    ocr_text TEXT,
                    corrected_text TEXT,
                    confidence REAL,
                    latency_ms INTEGER,
                    input_tokens INTEGER,
                    output_tokens INTEGER,
                    cost_usd REAL,
                    success BOOLEAN,
                    error_message TEXT,
                    metadata TEXT
                )
            """)
            conn.commit()

    def log_call(
        self,
        engine_id: str,
        model_version: str,
        ocr_text: str,
        corrected_text: str,
        confidence: float,
        latency_ms: int,
        success: bool = True,
        prompt_version: str = None,
        line_id: str = None,
        file_id: str = None,
        input_tokens: int = None,
        output_tokens: int = None,
        cost_usd: float = None,
        error_message: str = None,
        metadata: dict = None,
    ) -> int:
        """Log a single engine call.

        Returns:
            call_id for reference
        """
        timestamp = datetime.utcnow().isoformat()
        metadata_json = json.dumps(metadata or {})

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO engine_calls (
                    timestamp, engine_id, model_version, prompt_version,
                    line_id, file_id, ocr_text, corrected_text, confidence,
                    latency_ms, input_tokens, output_tokens, cost_usd,
                    success, error_message, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp, engine_id, model_version, prompt_version,
                    line_id, file_id, ocr_text, corrected_text, confidence,
                    latency_ms, input_tokens, output_tokens, cost_usd,
                    success, error_message, metadata_json,
                ),
            )
            conn.commit()
            return cursor.lastrowid

    def get_calls(self, engine_id: str = None, limit: int = 100) -> list:
        """Retrieve logged calls, optionally filtered by engine."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM engine_calls"
            params = []
            if engine_id:
                query += " WHERE engine_id = ?"
                params.append(engine_id)
            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)

            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_stats(self, engine_id: str = None) -> dict:
        """Get aggregate statistics for an engine."""
        with sqlite3.connect(self.db_path) as conn:
            query = """
                SELECT
                    COUNT(*) as total_calls,
                    SUM(CASE WHEN success THEN 1 ELSE 0 END) as successful_calls,
                    AVG(latency_ms) as avg_latency_ms,
                    SUM(input_tokens) as total_input_tokens,
                    SUM(output_tokens) as total_output_tokens,
                    SUM(cost_usd) as total_cost_usd,
                    AVG(confidence) as avg_confidence
                FROM engine_calls
            """
            params = []
            if engine_id:
                query += " WHERE engine_id = ?"
                params.append(engine_id)

            cursor = conn.execute(query, params)
            row = cursor.fetchone()
            return {
                "total_calls": row[0] or 0,
                "successful_calls": row[1] or 0,
                "avg_latency_ms": round(row[2], 2) if row[2] else None,
                "total_input_tokens": row[3] or 0,
                "total_output_tokens": row[4] or 0,
                "total_cost_usd": round(row[5], 4) if row[5] else None,
                "avg_confidence": round(row[6], 3) if row[6] else None,
            }
