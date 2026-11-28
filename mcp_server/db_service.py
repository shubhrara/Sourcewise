from typing import List, Dict, Any, Optional

# We reuse the existing get_db_connection function from backend.database
# This abstracts away the database path resolution and PRAGMA settings.
from backend.database import get_db_connection

def search_suppliers(
    name_query: Optional[str] = None, 
    category: Optional[str] = None, 
    min_rating: Optional[float] = None, 
    city: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Search for suppliers based on various criteria.
    Returns a list of dictionaries representing matching suppliers.
    """
    query = "SELECT * FROM suppliers WHERE 1=1"
    params = []
    
    if name_query:
        query += " AND company_name LIKE ?"
        params.append(f"%{name_query}%")

    if city:
        query += " AND city LIKE ?"
        params.append(f"%{city}%")
        
    if min_rating is not None:
        query += " AND rating >= ?"
        params.append(min_rating)
        
    if category:
        query += " AND supplier_id IN (SELECT DISTINCT supplier_id FROM products WHERE category = ?)"
        params.append(category)

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        # Convert sqlite3.Row to standard Python dictionary
        return [dict(row) for row in cursor.fetchall()]


def get_supplier(supplier_id: int) -> Optional[Dict[str, Any]]:
    """
    Retrieve details for a single supplier by ID.
    Returns a dictionary or None if not found.
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM suppliers WHERE supplier_id = ?", (supplier_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_supplier_products(supplier_id: int) -> List[Dict[str, Any]]:
    """
    Retrieve all products for a specific supplier.
    Returns a list of dictionaries representing products.
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products WHERE supplier_id = ?", (supplier_id,))
        return [dict(row) for row in cursor.fetchall()]


def get_supplier_certifications(supplier_id: int) -> Optional[Dict[str, Any]]:
    """
    Retrieve certifications for a specific supplier.
    Returns a dictionary or None if not found.
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM certifications WHERE supplier_id = ?", (supplier_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
