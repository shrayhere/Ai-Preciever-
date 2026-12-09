import json
from typing import Optional
from .db import get_db_connection


class ScanRecord:
    @staticmethod
    def _deserialize(row) -> dict:
        d = dict(row)
        for json_col in ("metadata_flags", "signals_agreed", "sub_scores"):
            val = d.get(json_col)
            if isinstance(val, str):
                try:
                    d[json_col] = json.loads(val)
                except Exception:
                    pass
        if d.get("signals_agreed") is None:
            d["signals_agreed"] = []
        if not isinstance(d.get("sub_scores"), dict):
            d["sub_scores"] = {
                "ai_score": d.get("ai_score"),
                "forensic_score": d.get("forensic_score") or 0.0,
                "ela_score": 0.0,
                "fft_score": 0.0,
                "noise_consistency_score": 0.0,
                "metadata_score": 0.0,
            }
        d["ai_available"] = bool(d.get("ai_available", 1))
        raw_time = d.get("upload_time") or ""
        if raw_time and "T" not in raw_time:
            d["upload_time_iso"] = raw_time.replace(" ", "T") + "Z"
        else:
            d["upload_time_iso"] = raw_time
        return d

    @staticmethod
    def create(
        filename: str,
        ai_score: Optional[float],
        forensic_score: float,
        metadata_flags: list,
        final_score: float,
        category: str,
        explanation: str,
        heatmap_path: str = "",
        session_id: Optional[str] = None,
        ai_available: bool = True,
        signals_agreed: Optional[list] = None,
        c2pa_generator: Optional[str] = None,
        sub_scores: Optional[dict] = None,
    ) -> int:
        conn = get_db_connection()
        cursor = conn.cursor()
        flags_str = json.dumps(metadata_flags) if isinstance(metadata_flags, (list, dict)) else str(metadata_flags)
        agreed_str = json.dumps(signals_agreed or [])
        sub_scores_str = json.dumps(sub_scores or {})

        cursor.execute(
            """
            INSERT INTO scans (
                session_id, filename, ai_score, ai_available, forensic_score,
                metadata_flags, sub_scores, signals_agreed, c2pa_generator,
                final_score, category, explanation, heatmap_path
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                filename,
                ai_score,
                1 if ai_available else 0,
                forensic_score,
                flags_str,
                sub_scores_str,
                agreed_str,
                c2pa_generator,
                final_score,
                category,
                explanation,
                heatmap_path,
            ),
        )

        scan_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return scan_id

    @staticmethod
    def get_by_id(scan_id: int, session_id: Optional[str] = None) -> Optional[dict]:
        conn = get_db_connection()
        cursor = conn.cursor()
        if session_id is not None:
            cursor.execute("SELECT * FROM scans WHERE id = ? AND session_id = ?", (scan_id, session_id))
        else:
            cursor.execute("SELECT * FROM scans WHERE id = ?", (scan_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return ScanRecord._deserialize(row)
        return None

    @staticmethod
    def get_recent(limit: int = 7, session_id: Optional[str] = None) -> list:
        conn = get_db_connection()
        cursor = conn.cursor()
        if session_id is not None:
            cursor.execute(
                "SELECT * FROM scans WHERE session_id = ? ORDER BY upload_time DESC, id DESC LIMIT ?",
                (session_id, limit),
            )
        else:
            cursor.execute("SELECT * FROM scans ORDER BY upload_time DESC, id DESC LIMIT ?", (limit,))
        rows = cursor.fetchall()
        conn.close()
        return [ScanRecord._deserialize(r) for r in rows]

    @staticmethod
    def delete_all(session_id: Optional[str] = None) -> list:
        conn = get_db_connection()
        cursor = conn.cursor()
        if session_id is not None:
            cursor.execute("SELECT filename, heatmap_path FROM scans WHERE session_id = ?", (session_id,))
            rows = cursor.fetchall()
            deleted_files = [dict(r) for r in rows]
            cursor.execute("DELETE FROM scans WHERE session_id = ?", (session_id,))
        else:
            cursor.execute("SELECT filename, heatmap_path FROM scans")
            rows = cursor.fetchall()
            deleted_files = [dict(r) for r in rows]
            cursor.execute("DELETE FROM scans")
        conn.commit()
        conn.close()
        return deleted_files
