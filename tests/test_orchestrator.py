"""Tests for the Orchestrator queue: batch processing, retry, review routing."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent.agent import RecordsAgent
from src.agent.llm import MockLLM
from src.models.records import IntakeRecord, ProcessedRecord, Decision, RecordType
from src.orchestrator.queue import OrchestratorQueue


def test_batch_runs_and_routes_escalations():
    q = OrchestratorQueue()
    q.enqueue(IntakeRecord("A", "invoice", title="Invoice", received_date="2024-04-02",
                           creator="Acquisitions Div", classification="PUBLIC"))
    q.enqueue(IntakeRecord("B", "sealed", title="Personnel", received_date="2024-05-10",
                           creator="Office of the Clerk", classification="RESTRICTED"))
    report = q.run(RecordsAgent(llm=MockLLM()).process)
    assert report.processed == 2
    assert report.escalated == 1
    assert len(report.review_queue) == 1


def test_transient_failure_is_retried_then_failed():
    q = OrchestratorQueue(max_retries=2)
    q.enqueue(IntakeRecord("C", "x", title="t", received_date="2024-04-02",
                           creator="Acquisitions Div", classification="PUBLIC"))

    calls = {"n": 0}
    def always_raises(_rec):
        calls["n"] += 1
        raise RuntimeError("transient")

    report = q.run(always_raises)
    assert report.failed == 1
    assert calls["n"] == 3   # 1 initial + 2 retries
