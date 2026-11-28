from typing import Optional, List, Dict, Any

# Import the existing FastMCP server instance
from mcp_server.server import mcp

# Import the service layers
import mcp_server.db_service as db
import mcp_server.fs_service as fs

def search_result(matches: List[Dict[str, Any]], noun: str) -> Dict[str, Any]:
    """Wrap a list of matches in an envelope that states the outcome explicitly.

    A bare ``[]`` is ambiguous to a model reading JSON: it is easily read as
    "the tool did not work" and then filled in from memory. Returning
    ``no_matches: true`` together with a message makes the empty case a fact the
    model has to report rather than something it can paper over.
    """
    count = len(matches)
    return {
        "matches": matches,
        "match_count": count,
        "no_matches": count == 0,
        "message": (
            f"No catalogue {noun} matched those filters. "
            "Report that nothing matched; do not name a supplier that was not returned."
            if count == 0
            else f"{count} catalogue {noun} matched."
        ),
    }


@mcp.tool()
def search_suppliers(
    name_query: Optional[str] = None, 
    category: Optional[str] = None, 
    min_rating: Optional[float] = None, 
    city: Optional[str] = None
) -> Dict[str, Any]:
    """
    Search for suppliers based on various criteria.

    Returns an object with `matches` (a list), `match_count`, `no_matches` and a
    `message`. When `no_matches` is true the catalogue holds no supplier for
    those filters: report that, and never substitute a supplier from memory.
    """
    return search_result(
        db.search_suppliers(
            name_query=name_query, 
            category=category, 
            min_rating=min_rating, 
            city=city
        ),
        "suppliers",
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
def get_supplier_procurement_inputs(supplier_id: int) -> Dict[str, Any]:
    """
    Retrieve a catalogue supplier translated into the SourceWise supplier model.

    Use this when you need to analyse a catalogue supplier with the scoring,
    risk, or negotiation skills: the returned dict is accepted directly by
    run_combined_supplier_evaluation, run_risk_comparison and
    run_negotiation_strategy. Includes a `source` block describing which fields
    were derived from catalogue signals.
    """
    result = db.get_supplier_procurement_inputs(supplier_id)
    if result is None:
        return {"error": f"Supplier {supplier_id} not found in the catalogue."}
    return result


@mcp.tool()
def search_suppliers_for_procurement(
    category: Optional[str] = None,
    min_trust_score: Optional[float] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """
    Search catalogue suppliers and return them already translated into the
    SourceWise supplier model, ready for comparison or risk analysis.

    Returns an object with `matches` (a list), `match_count`, `no_matches` and a
    `message`. When `no_matches` is true the catalogue holds no supplier for
    those filters: report that, and never substitute a supplier from memory.
    """
    return search_result(
        db.search_suppliers_for_procurement(
            category=category, min_trust_score=min_trust_score, limit=limit
        ),
        "suppliers",
    )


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
