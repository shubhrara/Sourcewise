import sqlite3
from pathlib import Path
from typing import Generator
from contextlib import contextmanager

# Determine the base directory and db path
BASE_DIR = Path(__file__).resolve().parent.parent
DB_DIR = BASE_DIR / "data"
DB_PATH = DB_DIR / "sourcewise.db"

@contextmanager
def get_db_connection() -> Generator[sqlite3.Connection, None, None]:
    """
    Creates and yields a SQLite connection.
    Enables foreign keys upon connection.
    """
    # Ensure the data directory exists
    DB_DIR.mkdir(parents=True, exist_ok=True)
    
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        # Enable foreign key support
        conn.execute("PRAGMA foreign_keys = ON;")
        # Set row factory to return dict-like rows
        conn.row_factory = sqlite3.Row
        yield conn
    finally:
        if conn:
            conn.close()
