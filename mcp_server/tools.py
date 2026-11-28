from typing import Optional, List, Dict, Any

# Import the existing FastMCP server instance
from mcp_server.server import mcp

# Import the service layers
import mcp_server.db_service as db
import mcp_server.fs_service as fs

@mcp.tool()
def search_suppliers(
    name_query: Optional[str] = None, 
    category: Optional[str] = None, 
    min_rating: Optional[float] = None, 
    city: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Search for suppliers based on various criteria.
    """
    return db.search_suppliers(
        name_query=name_query, 
        category=category, 
        min_rating=min_rating, 
        city=city
    )

@mcp.tool()
def get_supplier(supplier_id: int) -> Optional[Dict[str, Any]]:
    """
    Retrieve details for a single supplier by ID.
    """
    return db.get_supplier(supplier_id)

@mcp.tool()
def get_supplier_products(supplier_id: int) -> List[Dict[str, Any]]:
    """
    Retrieve all products for a specific supplier.
    """
    return db.get_supplier_products(supplier_id)

@mcp.tool()
def get_supplier_certifications(supplier_id: int) -> Optional[Dict[str, Any]]:
    """
    Retrieve certifications and trust score for a specific supplier.
    """
    return db.get_supplier_certifications(supplier_id)

@mcp.tool()
def get_supplier_profile(supplier_id: int) -> str:
    """
    Retrieve the rich Markdown profile for a supplier from the filesystem.
    Returns the markdown content or a message if not found.
    """
    content = fs.read_supplier_profile(supplier_id)
    if content is None:
        return f"Supplier profile for ID '{supplier_id}' not found."
    return content

@mcp.tool()
def load_rfq_template(template_name: str) -> str:
    """
    Retrieve an RFQ (Request for Quotation) template from the filesystem.
    Returns the markdown template content or a message if not found.
    """
    content = fs.read_rfq_template(template_name)
    if content is None:
        return f"RFQ template '{template_name}' not found."
    return content
