"""Tests for the agent's decision logic, tool use, and escalation gates."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent.agent import RecordsAgent
from src.agent.llm import MockLLM
from src.models.records import IntakeRecord, Decision, RecordType


def agent():
    return RecordsAgent(llm=MockLLM(), confidence_threshold=0.7)


def test_clean_record_is_accepted():
    rec = IntakeRecord("R-1", "Vendor invoice for supplies", title="Invoice 1",
                       received_date="2024-04-02", creator="Acquisitions Div",
                       classification="PUBLIC")
    out = agent().process(rec)
    assert out.decision in (Decision.ACCEPTED, Decision.ENRICHED)
    assert out.record_type == RecordType.ACQUISITION


def test_restricted_record_is_escalated():
    rec = IntakeRecord("R-2", "Sealed file", title="Personnel record",
                       received_date="2024-05-10", creator="Office of the Clerk",
                       classification="RESTRICTED")
    out = agent().process(rec)
    assert out.decision == Decision.ESCALATED
    assert "Restricted" in out.escalation_reason


def test_missing_title_is_repaired_via_tool():
    rec = IntakeRecord("R-3", "Quarterly acquisitions report\nmore text",
                       title=None, received_date="2024-04-02",
                       creator="Acquisitions Div", classification="PUBLIC")
    out = agent().process(rec)
    # title was recovered by the extract_title tool
    assert out.fields.get("title")
    assert any("extract_title" in step for step in out.trace)


def test_noniso_date_is_normalized():
    rec = IntakeRecord("R-4", "Vendor invoice", title="Invoice",
                       received_date="05/09/2024", creator="Acquisitions Div",
                       classification="PUBLIC")
    out = agent().process(rec)
    assert out.fields.get("received_date") == "2024-05-09"


def test_invalid_classification_escalates():
    rec = IntakeRecord("R-5", "Vendor invoice", title="Invoice",
                       received_date="2024-04-02", creator="Acquisitions Div",
                       classification="SECRET-XYZ")
    out = agent().process(rec)
    assert out.decision == Decision.ESCALATED


def test_trace_is_populated_for_audit():
    rec = IntakeRecord("R-6", "Vendor invoice", title="Invoice",
                       received_date="2024-04-02", creator="Acquisitions Div",
                       classification="PUBLIC")
    out = agent().process(rec)
    assert len(out.trace) >= 3   # audit trail exists
