"""
Tools the agent can invoke. In an agentic system the LLM decides *which* of these
to call and in *what order*; the tools are deterministic, testable functions that
touch the outside world (validation rules, reference data, filing system).

This mirrors a UiPath solution where the agent orchestrates activities/queues.
"""
from __future__ import annotations
import re
from datetime import datetime
from typing import Any

from src.models.records import IntakeRecord, ValidationIssue, RecordType

# --- Reference data (would be a DB / Orchestrator asset in production) ----------
VALID_CLASSIFICATIONS = {"PUBLIC", "RESTRICTED"}
KNOWN_CREATORS = {"Office of the Clerk", "Acquisitions Div", "Copyright Office",
                  "Congressional Research Service", "Manuscript Division"}

_TYPE_KEYWORDS = {
    RecordType.CORRESPONDENCE: ["letter", "memo", "correspondence", "email"],
    RecordType.ACQUISITION: ["invoice", "acquisition", "purchase", "vendor", "donation"],
    RecordType.LEGISLATIVE: ["bill", "resolution", "hearing", "statute", "congress"],
}


def validate_schema(record: IntakeRecord) -> list[ValidationIssue]:
    """Deterministic field-level validation -- the 'rules' half of the system."""
    issues: list[ValidationIssue] = []

    if not record.title or not record.title.strip():
        issues.append(ValidationIssue("title", "error", "Missing title"))

    if record.classification and record.classification.upper() not in VALID_CLASSIFICATIONS:
        issues.append(ValidationIssue(
            "classification", "error",
            f"Invalid classification '{record.classification}'"))

    if record.received_date:
        if not _is_iso_date(record.received_date):
            issues.append(ValidationIssue(
                "received_date", "error",
                f"Date not ISO-8601: '{record.received_date}'"))
    else:
        issues.append(ValidationIssue("received_date", "warning", "Missing received_date"))

    if record.creator and record.creator not in KNOWN_CREATORS:
        issues.append(ValidationIssue(
            "creator", "warning", f"Unrecognized creator '{record.creator}'"))

    return issues


def classify_by_rules(record: IntakeRecord) -> tuple[RecordType, float]:
    """Fast keyword classifier. Returns (type, confidence 0-1)."""
    text = f"{record.title or ''} {record.raw_text}".lower()
    best, best_hits = RecordType.UNKNOWN, 0
    for rtype, kws in _TYPE_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in text)
        if hits > best_hits:
            best, best_hits = rtype, hits
    confidence = min(0.5 + 0.15 * best_hits, 0.95) if best_hits else 0.0
    return best, confidence


def normalize_date(value: str) -> str | None:
    """Tool the agent calls to repair non-ISO dates it encounters."""
    for fmt in ("%m/%d/%Y", "%B %d, %Y", "%d %b %Y", "%Y-%m-%d", "%m-%d-%Y"):
        try:
            return datetime.strptime(value.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def extract_title(raw_text: str) -> str | None:
    """Heuristic title extraction the agent can call when title is missing."""
    for line in raw_text.splitlines():
        line = line.strip()
        if 5 <= len(line) <= 120:
            return line
    return None


def file_record(record_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    """Terminal 'side effect': hand a clean record to the records system."""
    return {"filed": True, "record_id": record_id, "location": f"repository://records/{record_id}"}


def _is_iso_date(value: str) -> bool:
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


# Registry the agent reads to know what it can do (name -> callable).
TOOLS = {
    "validate_schema": validate_schema,
    "classify_by_rules": classify_by_rules,
    "normalize_date": normalize_date,
    "extract_title": extract_title,
    "file_record": file_record,
}
