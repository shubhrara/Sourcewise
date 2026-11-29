"""
documents.py

Minimal document intake for SourceWise.

Before this module existed the application could only accept JSON pasted into a
form: ``utils/document_utils.py`` was an empty docstring and no PDF library was
installed, so a ``.pdf`` upload could never have worked. This module adds the
smallest honest capability:

    1. Extract text from a real document (PDF text layer, CSV, JSON, plain text).
    2. Interpret that text as procurement records of a known ``kind``.
    3. Validate and report what was missing or out of range.

It does **not** do OCR. A scanned PDF has no text layer, and rather than
returning empty records and letting a workflow proceed on nothing, that case is
rejected with an explicit message.

The parser understands two layouts:

    Key: Value                    -> one record (supplier, RFQ, proposal header)
    #COLUMNS: a,b,c
    Quote: v1 | v2 | v3           -> one record per line (quotes, proposal rows)

Labels are matched case-insensitively through an alias table, so
"On Time Delivery Pct", "on_time_delivery_pct" and "On-Time Delivery (%)" all
resolve to the same field.
"""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional

# Kinds of document the API accepts.
DOCUMENT_KINDS = ("supplier", "suppliers", "rfq", "quotes", "proposal")

PDF_MAGIC = b"%PDF-"


class DocumentError(Exception):
    """A document could not be read or interpreted.

    Carries an HTTP-style status so the API layer does not have to guess
    whether the caller sent something unsupported (415) or something broken
    (422).
    """

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ---------------------------------------------------------------------------
# Field aliases
# ---------------------------------------------------------------------------

_ALIASES: dict[str, str] = {
    # supplier
    "supplier id": "supplier_id",
    "supplierid": "supplier_id",
    "vendor id": "supplier_id",
    "supplier name": "supplier_name",
    "supplier": "supplier_name",
    "vendor name": "supplier_name",
    "company name": "supplier_name",
    "country": "country",
    "region": "region",
    "industry": "industry",
    "years in business": "years_in_business",
    "annual revenue usd": "annual_revenue_usd",
    "annual revenue": "annual_revenue_usd",
    "credit rating": "credit_rating",
    "on time delivery pct": "on_time_delivery_pct",
    "on time delivery": "on_time_delivery_pct",
    "on-time delivery": "on_time_delivery_pct",
    "otd": "on_time_delivery_pct",
    "defect rate pct": "defect_rate_pct",
    "defect rate": "defect_rate_pct",
    "current utilisation pct": "current_utilisation_pct",
    "capacity utilisation pct": "current_utilisation_pct",
    "utilisation": "current_utilisation_pct",
    "certifications": "certifications",
    "regulatory violations last 3y": "regulatory_violations_last_3y",
    "regulatory violations 3y": "regulatory_violations_last_3y",
    "export control compliant": "export_control_compliant",
    "single source risk": "single_source_risk",
    "single source": "single_source_risk",
    "geographic risk score": "geographic_risk_score",
    "geopolitical index": "geopolitical_index",
    "esg score": "esg_score",
    # rfq
    "rfq id": "rfq_id",
    "rfq reference": "rfq_id",
    "title": "title",
    "buyer name": "buyer_name",
    "buyer": "buyer_name",
    "required quantity": "required_quantity",
    "quantity": "required_quantity",
    "target unit price": "target_unit_price",
    "target price": "target_unit_price",
    "target lead time days": "target_lead_time_days",
    "target lead time": "target_lead_time_days",
    "target payment terms days": "target_payment_terms_days",
    "required incoterms": "required_incoterms",
    "incoterms": "incoterms",
    "currency": "currency",
    "required certifications": "required_certifications",
    # quote / proposal row
    "quote id": "quote_id",
    "unit price": "unit_price",
    "total price": "total_price",
    "total cost": "total_price",
    "moq": "moq",
    "minimum order quantity": "moq",
    "lead time days": "lead_time_days",
    "lead time": "lead_time_days",
    "payment terms days": "payment_terms_days",
    "certifications provided": "certifications_provided",
    "defect rate pct ": "defect_rate_pct",
    # proposal header / rows
    "report id": "report_id",
    "report reference": "report_id",
    "category": "category",
    "author": "author",
    "version": "version",
    "scorecard score": "scorecard_score",
    "rfq unit price": "rfq_unit_price",
    "rfq lead time days": "rfq_lead_time_days",
    "overall risk score": "overall_risk_score",
    "negotiation target price": "negotiation_target_price",
    "net leverage": "net_leverage",
}

_NUMERIC_FIELDS = {
    "years_in_business", "annual_revenue_usd", "on_time_delivery_pct",
    "defect_rate_pct", "current_utilisation_pct", "regulatory_violations_last_3y",
    "geographic_risk_score", "geopolitical_index", "esg_score",
    "required_quantity", "target_unit_price", "target_lead_time_days",
    "target_payment_terms_days", "unit_price", "total_price", "moq",
    "lead_time_days", "payment_terms_days", "scorecard_score",
    "rfq_unit_price", "rfq_lead_time_days", "overall_risk_score",
    "negotiation_target_price",
}

_LIST_FIELDS = {"certifications", "required_certifications", "certifications_provided"}
_BOOL_FIELDS = {"export_control_compliant", "single_source_risk"}

_RANGES = {
    "on_time_delivery_pct": (0.0, 100.0),
    "defect_rate_pct": (0.0, 100.0),
    "current_utilisation_pct": (0.0, 100.0),
    "esg_score": (0.0, 100.0),
    "scorecard_score": (0.0, 100.0),
    "overall_risk_score": (0.0, 100.0),
    "target_payment_terms_days": (0, 3650),
}

_REQUIRED = {
    "supplier": ("supplier_id", "supplier_name"),
    "rfq": ("rfq_id", "target_unit_price"),
    "quotes": ("quote_id", "supplier_id", "unit_price"),
    "proposal": ("report_id", "title", "category"),
}


def _normalise_label(label: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", " ", label.strip().lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _canonical_field(label: str) -> Optional[str]:
    key = _normalise_label(label)
    if key in _ALIASES:
        return _ALIASES[key]
    if key in _NUMERIC_FIELDS or key in _LIST_FIELDS or key in _BOOL_FIELDS:
        return key
    return None


def _coerce(field_name: str, raw: str) -> tuple[Any, Optional[str]]:
    """Convert a raw string to the field's type, returning (value, warning)."""
    text = raw.strip()
    if text == "":
        return None, f"'{field_name}' was present but empty."

    if field_name in _LIST_FIELDS:
        if text.lower() in {"none", "n/a", "na", "nil", "-"}:
            return [], None
        parts = [p.strip() for p in re.split(r"[;,]", text) if p.strip()]
        return parts, None

    if field_name in _BOOL_FIELDS:
        lowered = text.lower()
        if lowered in {"true", "yes", "y", "1"}:
            return True, None
        if lowered in {"false", "no", "n", "0"}:
            return False, None
        return None, f"'{field_name}' value '{text}' is not a boolean."

    if field_name in _NUMERIC_FIELDS:
        numeric = text.replace(",", "").replace("%", "").replace("$", "").strip()
        try:
            value = float(numeric)
        except ValueError:
            return None, f"'{field_name}' value '{text}' is not numeric."
        bounds = _RANGES.get(field_name)
        if bounds and not (bounds[0] <= value <= bounds[1]):
            return value, (
                f"'{field_name}' value {value} is outside the expected range "
                f"{bounds[0]:g}–{bounds[1]:g}."
            )
        if field_name in {"years_in_business", "required_quantity", "moq", "lead_time_days", "payment_terms_days"}:
            return int(value), None
        return value, None

    return text, None


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

@dataclass
class Extraction:
    """Raw text plus how it was obtained."""

    text: str
    parser: str
    pages: int = 0


def _extract_pdf(data: bytes) -> Extraction:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise DocumentError(
            "PDF support is not installed on this server (pypdf missing).",
            status_code=503,
        ) from exc

    try:
        reader = PdfReader(io.BytesIO(data))
        if getattr(reader, "is_encrypted", False):
            raise DocumentError("Encrypted PDFs are not supported.")
        pages = len(reader.pages)
        chunks = [(page.extract_text() or "") for page in reader.pages]
    except DocumentError:
        raise
    except Exception as exc:  # noqa: BLE001 - pypdf raises many types
        raise DocumentError(
            f"The PDF could not be read: {type(exc).__name__}. "
            "It may be truncated or not a real PDF."
        ) from exc

    text = "\n".join(chunks)
    if not text.strip():
        raise DocumentError(
            "The PDF contains no extractable text. It is most likely a scanned "
            "or image-only document, and OCR is not implemented. Supply a "
            "text-based PDF, or enter the data manually."
        )
    return Extraction(text=text, parser="pdf:text-layer", pages=pages)


def _extract_csv(text: str) -> Extraction:
    # Validation only; interpretation happens in parse_csv_records.
    if not text.strip():
        raise DocumentError("The CSV file is empty.")
    return Extraction(text=text, parser="csv")


def _extract_json(text: str) -> Extraction:
    if not text.strip():
        raise DocumentError("The JSON file is empty.")
    try:
        json.loads(text)
    except ValueError as exc:
        raise DocumentError(f"The JSON file is not valid JSON: {exc}") from exc
    return Extraction(text=text, parser="json")


def extract_text(filename: str, data: bytes) -> Extraction:
    """Return extractable text for a document, or raise :class:`DocumentError`."""
    if not data:
        raise DocumentError("The uploaded file is empty.")

    lowered = (filename or "").lower()

    if data.lstrip()[:5] == PDF_MAGIC or lowered.endswith(".pdf"):
        return _extract_pdf(data)

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("latin-1")
        except UnicodeDecodeError as exc:
            raise DocumentError(
                "The file is not valid UTF-8 or Latin-1 text."
            ) from exc

    if lowered.endswith(".csv"):
        return _extract_csv(text)
    if lowered.endswith(".json"):
        return _extract_json(text)

    if not text.strip():
        raise DocumentError("The file contains no text.")
    return Extraction(text=text, parser="text")


# ---------------------------------------------------------------------------
# Interpretation
# ---------------------------------------------------------------------------

@dataclass
class ParseResult:
    kind: str
    records: list[dict[str, Any]]
    warnings: list[str] = field(default_factory=list)
    fields_seen: list[str] = field(default_factory=list)
    # A proposal carries a header block (report id, title, category) alongside
    # its per-supplier rows, so those two layers cannot share one record list.
    metadata: dict[str, Any] = field(default_factory=dict)


def _split_kv(line: str) -> Optional[tuple[str, str]]:
    if ":" not in line:
        return None
    label, _, value = line.partition(":")
    if not label.strip():
        return None
    return label, value


def _parse_pipe_rows(lines: list[str]) -> list[dict[str, Any]]:
    """Handle '#COLUMNS: a,b' followed by 'Quote: v1 | v2' style rows."""
    columns: list[str] = []
    rows: list[dict[str, Any]] = []

    for line in lines:
        stripped = line.strip()
        upper = stripped.upper()

        if upper.startswith("#COLUMNS:"):
            raw = stripped.split(":", 1)[1]
            columns = [
                _canonical_field(part) or _normalise_label(part).replace(" ", "_")
                for part in raw.split(",")
                if part.strip()
            ]
            continue

        for prefix in ("QUOTE:", "SUPPLIER:"):
            if upper.startswith(prefix):
                payload = stripped[len(prefix):]
                values = [v.strip() for v in payload.split("|")]
                if not columns:
                    raise DocumentError(
                        "A record row was found before any '#COLUMNS:' header, so "
                        "its fields cannot be identified."
                    )
                if len(values) != len(columns):
                    rows.append({"__error__": (
                        f"Row has {len(values)} values but {len(columns)} columns "
                        "were declared."
                    )})
                    continue
                rows.append(dict(zip(columns, values)))
                break

    return rows


def _parse_header(
    lines: list[str], warnings: list[str], fields_seen: list[str]
) -> dict[str, Any]:
    """Collect 'Label: value' lines into one record."""
    header: dict[str, Any] = {}
    for line in lines:
        split = _split_kv(line)
        if not split:
            continue
        label, raw_value = split
        canonical = _canonical_field(label)
        if canonical is None:
            continue
        value, warning = _coerce(canonical, raw_value)
        if warning:
            warnings.append(warning)
        if value is not None:
            header[canonical] = value
            if canonical not in fields_seen:
                fields_seen.append(canonical)
    return header


def parse_records(text: str, kind: str) -> ParseResult:
    """Interpret extracted text as records of ``kind``."""
    if kind not in DOCUMENT_KINDS:
        raise DocumentError(
            f"Unsupported document kind '{kind}'. Expected one of {DOCUMENT_KINDS}.",
            status_code=415,
        )

    lines = [
        line for line in text.splitlines()
        # Keep the #COLUMNS directive; drop other comment/heading lines.
        if line.strip() and (not line.lstrip().startswith("#") or line.strip().upper().startswith("#COLUMNS:"))
    ]

    warnings: list[str] = []
    fields_seen: list[str] = []

    rows = _parse_pipe_rows(lines)
    if rows:
        records: list[dict[str, Any]] = []
        for position, row in enumerate(rows, start=1):
            if "__error__" in row:
                warnings.append(f"Row {position} skipped: {row['__error__']}")
                continue
            record: dict[str, Any] = {}
            for column, raw in row.items():
                value, warning = _coerce(column, raw)
                if warning:
                    warnings.append(f"Row {position}: {warning}")
                if value is not None:
                    record[column] = value
                    if column not in fields_seen:
                        fields_seen.append(column)
            records.append(record)
    else:
        header = _parse_header(lines, warnings, fields_seen)
        records = [header] if header else []

    if not records:
        raise DocumentError(
            "No procurement records could be read from this document. Expected "
            "lines like 'Supplier Name: Acme' or a '#COLUMNS:' table."
        )

    metadata: dict[str, Any] = {}

    if kind == "proposal":
        # The header block describes the report; the rows describe suppliers.
        # Validating report metadata against each supplier row would reject
        # every valid proposal.
        metadata = _parse_header(lines, [], fields_seen)
        missing = [name for name in _REQUIRED["proposal"] if not metadata.get(name)]
        if missing:
            raise DocumentError(
                "The proposal header is missing required field(s): "
                + ", ".join(missing)
                + ". Supply them and retry."
            )
        for index, record in enumerate(records, start=1):
            if not record.get("supplier_name"):
                warnings.append(f"Row {index} has no supplier name.")
    else:
        required = _REQUIRED.get(kind, ())
        for index, record in enumerate(records, start=1):
            missing = [name for name in required if not record.get(name)]
            if missing:
                label = f"Record {index}" if len(records) > 1 else "The document"
                warnings.append(
                    f"{label} is missing required field(s): {', '.join(missing)}."
                )
        if warnings and all("missing required field" in w for w in warnings):
            raise DocumentError(" ".join(warnings) + " Supply the missing values and retry.")

    return ParseResult(
        kind=kind,
        records=records,
        warnings=warnings,
        fields_seen=fields_seen,
        metadata=metadata,
    )


def parse_csv_records(text: str, kind: str) -> ParseResult:
    """Interpret CSV through the header row rather than label matching."""
    _validate_csv_shape(text)
    try:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise DocumentError("The CSV has no header row.")
        records: list[dict[str, Any]] = []
        warnings: list[str] = []
        fields_seen: list[str] = []

        for position, row in enumerate(reader, start=1):
            record: dict[str, Any] = {}
            for label, raw in row.items():
                if label is None or raw is None:
                    continue
                canonical = _canonical_field(label)
                if canonical is None:
                    continue
                value, warning = _coerce(canonical, raw)
                if warning:
                    warnings.append(f"Row {position}: {warning}")
                if value is not None:
                    record[canonical] = value
                    if canonical not in fields_seen:
                        fields_seen.append(canonical)
            if record:
                records.append(record)
    except DocumentError:
        raise
    except Exception as exc:  # noqa: BLE001 - csv module raises various
        raise DocumentError(f"The CSV could not be parsed: {exc}") from exc

    if not records:
        raise DocumentError(
            "The CSV contained no usable rows. Check that the header names match "
            "supplier fields such as supplier_id and supplier_name."
        )

    return ParseResult(kind=kind, records=records, warnings=warnings, fields_seen=fields_seen)


# Keys that wrap a record list in this project's exported JSON documents.
_JSON_WRAPPER_KEYS = ("quotes", "suppliers", "rfqs", "records", "items", "data", "results")


def _validate_csv_shape(text: str) -> None:
    """Reject a CSV whose rows do not line up with its header.

    ``csv.DictReader`` pads and truncates ragged rows silently, so a truncated
    file (a row missing a column, or an unterminated quoted field) used to be
    accepted as valid records with no warning at all.
    """
    try:
        rows = list(csv.reader(io.StringIO(text), strict=True))
    except csv.Error as exc:
        raise DocumentError(
            f"The CSV is not well formed: {exc}. Check for unterminated quotes."
        ) from exc
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if len(rows) < 2:
        return
    width = len(rows[0])
    for index, row in enumerate(rows[1:], start=2):
        if len(row) != width:
            raise DocumentError(
                f"Row {index} has {len(row)} fields but the header has {width}. "
                "Fix the row so every record lines up with its columns."
            )


def _json_records(payload: Any) -> list[Any]:
    """Return the record list from a JSON document.

    Accepts a bare list, a single record object, and the wrapper form this
    project's own exporters produce (``{"quotes": [...]}``). Wrapper documents
    used to come back as one record, so a 12-quote export extracted a single
    nested blob.
    """
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in _JSON_WRAPPER_KEYS:
            value = payload.get(key)
            if isinstance(value, list) and value:
                return value
    return [payload]


def document_to_records(filename: str, data: bytes, kind: str) -> tuple[ParseResult, Extraction]:
    """Extract then interpret a document in one step."""
    extraction = extract_text(filename, data)
    if extraction.parser == "json":
        # JSON is already structured; reuse the same field vocabulary.
        payload = json.loads(extraction.text)
        records = _json_records(payload)
        if not records:
            raise DocumentError("The JSON document contained no records.")
        normalised = []
        for record in records:
            if not isinstance(record, dict):
                raise DocumentError("Each JSON record must be an object.")
            normalised.append(record)
        return (
            ParseResult(kind=kind, records=normalised, warnings=[], fields_seen=sorted({k for r in normalised for k in r})),
            extraction,
        )
    if extraction.parser == "csv":
        return parse_csv_records(extraction.text, kind), extraction
    return parse_records(extraction.text, kind), extraction
