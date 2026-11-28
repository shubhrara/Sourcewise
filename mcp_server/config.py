from pathlib import Path

# Detect the project root (assuming this file is in mcp_server/config.py)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Define reusable directory constants
DATA_DIR = PROJECT_ROOT / "data"
SUPPLIER_PROFILES_DIR = DATA_DIR / "supplier_profiles"
RFQ_TEMPLATES_DIR = DATA_DIR / "rfq_templates"

# Define database path
DATABASE_PATH = DATA_DIR / "sourcewise.db"

# Automatically create the required data directories if they do not exist
SUPPLIER_PROFILES_DIR.mkdir(parents=True, exist_ok=True)
RFQ_TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
