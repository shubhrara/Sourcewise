from typing import List, Dict, Any, Optional

# We reuse the existing get_db_connection function from backend.database
# This abstracts away the database path resolution and PRAGMA settings.
from backend.database import get_db_connection
from mcp_server.mapping import to_supplier_model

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


def get_supplier_procurement_inputs(supplier_id: int) -> Optional[Dict[str, Any]]:
    """
    Return a supplier translated into the SourceWise supplier model.

    This is the bridge that lets agents analyse catalogue suppliers with the
    existing skills instead of requiring the caller to hand-build a payload.
    Returns None when the supplier does not exist.
    """
    supplier = get_supplier(supplier_id)
    if supplier is None:
        return None
    products = get_supplier_products(supplier_id)
    certification = get_supplier_certifications(supplier_id)
    return to_supplier_model(supplier, products, certification)


def search_suppliers_for_procurement(
    category: Optional[str] = None,
    min_trust_score: Optional[float] = None,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """
    Return catalogue suppliers already translated into the SourceWise model.
    Useful for run_supplier_comparison and run_risk_comparison inputs.
    """
    query = (
        "SELECT s.* FROM suppliers s "
        "LEFT JOIN certifications c ON c.supplier_id = s.supplier_id WHERE 1=1"
    )
    params: List[Any] = []
    if category:
        query += (
            " AND s.supplier_id IN "
            "(SELECT DISTINCT supplier_id FROM products WHERE category = ?)"
        )
        params.append(category)
    if min_trust_score is not None:
        query += " AND COALESCE(c.trust_score, 0) >= ?"
        params.append(min_trust_score)
    query += " ORDER BY COALESCE(c.trust_score, 0) DESC, s.rating DESC LIMIT ?"
    params.append(int(limit))

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = [dict(row) for row in cursor.fetchall()]

    translated: List[Dict[str, Any]] = []
    for row in rows:
        sid = row["supplier_id"]
        translated.append(
            to_supplier_model(
                row,
                get_supplier_products(sid),
                get_supplier_certifications(sid),
            )
        )
    return translated
