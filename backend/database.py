import os
import sqlite3
from pathlib import Path
from typing import Generator
from contextlib import contextmanager

# Determine the base directory and db path
BASE_DIR = Path(__file__).resolve().parent.parent

# ``SOURCEWISE_DB_PATH`` relocates the catalogue *and* the run history, which is
# what a host with a persistent disk needs: the checkout is rebuilt on every
# deploy, so a database stored next to the source would be thrown away. The
# default stays ``data/sourcewise.db`` so local development and the test suite
# are unchanged.
DEFAULT_DB_PATH: Path = BASE_DIR / "data" / "sourcewise.db"
DB_PATH: Path = Path(os.environ.get("SOURCEWISE_DB_PATH") or DEFAULT_DB_PATH)
DB_DIR: Path = DB_PATH.parent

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
