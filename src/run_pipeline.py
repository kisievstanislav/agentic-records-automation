"""Entry point: load records, run them through the orchestrated agent, print an audit."""
from __future__ import annotations
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent.agent import RecordsAgent
from src.models.records import IntakeRecord
from src.orchestrator.queue import OrchestratorQueue


def load_records(path: str) -> list[IntakeRecord]:
    with open(path, encoding="utf-8") as fh:
        return [IntakeRecord(**row) for row in json.load(fh)]


def main() -> None:
    data_path = os.path.join(os.path.dirname(__file__), "..", "data", "sample_records.json")
    agent = RecordsAgent()
    queue = OrchestratorQueue(max_retries=2)
    for rec in load_records(data_path):
        queue.enqueue(rec)

    report = queue.run(agent.process)

    print("=== Agentic Records Automation: run complete ===")
    print(report.summary(), "\n")
    for item in report.review_queue:
        print(f"[HUMAN REVIEW] {item.record_id}: {item.escalation_reason}")
    print()
    print(f"LLM backend: {type(agent.llm).__name__} "
          f"({'live' if os.getenv('OPENAI_API_KEY') else 'offline mock'})")


if __name__ == "__main__":
    main()
