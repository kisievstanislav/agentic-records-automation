"""
Orchestrator/queue simulation.

Models the UiPath Orchestrator pattern in plain Python: a transactional queue of
work items processed by 'robots', with retry, status tracking, and a separate
human-review queue for escalations. No UiPath license needed to run or grade it.
"""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from src.models.records import IntakeRecord, ProcessedRecord, Decision


class Status(str, Enum):
    NEW = "NEW"
    IN_PROGRESS = "IN_PROGRESS"
    SUCCESSFUL = "SUCCESSFUL"
    FAILED = "FAILED"
    RETRIED = "RETRIED"


@dataclass
class QueueItem:
    record: IntakeRecord
    status: Status = Status.NEW
    attempts: int = 0
    result: ProcessedRecord | None = None


@dataclass
class RunReport:
    processed: int = 0
    successful: int = 0
    escalated: int = 0
    failed: int = 0
    review_queue: list[ProcessedRecord] = field(default_factory=list)

    def summary(self) -> str:
        return (f"processed={self.processed} successful={self.successful} "
                f"escalated={self.escalated} failed={self.failed} "
                f"review_queue={len(self.review_queue)}")


class OrchestratorQueue:
    """Transactional queue with bounded retry, mirroring REFramework behavior."""

    def __init__(self, max_retries: int = 2):
        self._queue: deque[QueueItem] = deque()
        self.max_retries = max_retries

    def enqueue(self, record: IntakeRecord) -> None:
        self._queue.append(QueueItem(record=record))

    def run(self, worker: Callable[[IntakeRecord], ProcessedRecord]) -> RunReport:
        report = RunReport()
        while self._queue:
            item = self._queue.popleft()
            item.status = Status.IN_PROGRESS
            item.attempts += 1
            try:
                result = worker(item.record)
                item.result = result
                report.processed += 1
                if result.decision == Decision.ESCALATED:
                    item.status = Status.SUCCESSFUL   # handled: routed to humans
                    report.escalated += 1
                    report.review_queue.append(result)
                else:
                    item.status = Status.SUCCESSFUL
                    report.successful += 1
            except Exception:                          # transient failure -> retry
                if item.attempts <= self.max_retries:
                    item.status = Status.RETRIED
                    self._queue.append(item)
                else:
                    item.status = Status.FAILED
                    report.failed += 1
        return report
