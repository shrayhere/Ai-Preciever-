import sqlite3
import os
import shutil
import tempfile

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LOCAL_DB_PATH = os.path.join(BASE_DIR, "deepverify.db")


def get_db_path():
    try:
        test_path = os.path.join(BASE_DIR, ".db_write_test")
        with open(test_path, "w") as f:
            f.write("test")
        os.remove(test_path)
        return LOCAL_DB_PATH
    except Exception:
        tmp_db_path = os.path.join(tempfile.gettempdir(), "deepverify.db")
        if not os.path.exists(tmp_db_path) and os.path.exists(LOCAL_DB_PATH):
            try:
                shutil.copy2(LOCAL_DB_PATH, tmp_db_path)
            except Exception:
                pass
        return tmp_db_path


def get_db_connection():
    db_file = get_db_path()
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Creates SQLite scans table if it does not exist and migrates missing columns."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            filename TEXT NOT NULL,
            upload_time DATETIME DEFAULT CURRENT_TIMESTAMP,
            ai_score REAL,
            ai_available INTEGER DEFAULT 1,
            forensic_score REAL,
            metadata_flags TEXT,
            sub_scores TEXT,
            signals_agreed TEXT,
            c2pa_generator TEXT,
            final_score REAL,
            category TEXT,
            explanation TEXT,
            heatmap_path TEXT
        );
        """)
        cursor.execute("PRAGMA table_info(scans)")
        existing_cols = {row["name"] for row in cursor.fetchall()}
        migrations = [
            ("session_id", "TEXT"),
            ("ai_available", "INTEGER DEFAULT 1"),
            ("sub_scores", "TEXT"),
            ("signals_agreed", "TEXT"),
            ("c2pa_generator", "TEXT"),
        ]
        for col_name, col_type in migrations:
            if col_name not in existing_cols:
                cursor.execute(f"ALTER TABLE scans ADD COLUMN {col_name} {col_type}")

        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Database init warning: {e}")
