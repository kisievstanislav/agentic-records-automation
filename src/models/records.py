"""Domain models for the records intake & validation pipeline."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import date
from enum import Enum
from typing import Any, Optional


class Decision(str, Enum):
    """Terminal decisions the agent can reach for a record."""
    ACCEPTED = "ACCEPTED"                 # clean, auto-filed
    ENRICHED = "ENRICHED"                 # agent repaired/filled fields, then accepted
    ESCALATED = "ESCALATED"              # low confidence / policy trip -> human review
    REJECTED = "REJECTED"                # unrecoverable, sent back to source


class RecordType(str, Enum):
    CORRESPONDENCE = "CORRESPONDENCE"
    ACQUISITION = "ACQUISITION"
    LEGISLATIVE = "LEGISLATIVE"
    UNKNOWN = "UNKNOWN"


@dataclass
class IntakeRecord:
    """A raw record arriving from an upstream feed (e.g., scanned intake form)."""
    record_id: str
    raw_text: str
    title: Optional[str] = None
    record_type: Optional[str] = None
    received_date: Optional[str] = None
    creator: Optional[str] = None
    classification: Optional[str] = None   # PUBLIC / RESTRICTED
    source_system: str = "intake-feed"


@dataclass
class ValidationIssue:
    field: str
    severity: str            # "error" | "warning"
    message: str


@dataclass
class ProcessedRecord:
    """The audited output the agent produces for every input record."""
    record_id: str
    decision: Decision
    record_type: RecordType
    confidence: float
    fields: dict[str, Any] = field(default_factory=dict)
    issues: list[ValidationIssue] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)   # ordered agent reasoning steps
    escalation_reason: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["decision"] = self.decision.value
        d["record_type"] = self.record_type.value
        return d
