import os
from typing import Optional
from mcp_server.config import SUPPLIER_PROFILES_DIR, RFQ_TEMPLATES_DIR

def read_supplier_profile(supplier_id: int) -> Optional[str]:
    """
    Reads a markdown profile for a supplier from the filesystem.
    Uses the supplier's integer ID as the filename (e.g. 1.md).
    """
    file_path = SUPPLIER_PROFILES_DIR / f"{supplier_id}.md"
    
    if file_path.exists() and file_path.is_file():
        return file_path.read_text(encoding="utf-8")
    return None

def read_rfq_template(template_name: str) -> Optional[str]:
    """
    Reads a markdown RFQ (Request for Quotation) template from the filesystem.
    Performs basic sanitization to prevent directory traversal.
    """
    # Simple sanitization to keep paths safe
    safe_name = "".join(c for c in template_name if c.isalnum() or c in " _-").strip()
    file_path = RFQ_TEMPLATES_DIR / f"{safe_name}.md"
    
    if file_path.exists() and file_path.is_file():
        return file_path.read_text(encoding="utf-8")
    return None
