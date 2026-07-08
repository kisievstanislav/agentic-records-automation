"""
RecordsAgent: the agentic core.

'Agentic' here means the component runs an autonomous, multi-step loop -- it
assesses a record, INVOKES TOOLS to repair/enrich it, consults an LLM for a
judgment call, and decides its own next action -- including escalating to a
human when confidence is low or policy is triggered. It is not a fixed script.

Autonomy is deliberately bounded: a confidence threshold and an explicit
sensitive-data policy force human-in-the-loop review for the cases that matter.
"""
from __future__ import annotations

from src.agent.llm import BaseLLM, get_llm
from src.models.records import (
    Decision, IntakeRecord, ProcessedRecord, RecordType, ValidationIssue,
)
from src.tools import tools as T

SYSTEM_PROMPT = (
    "You are a records-intake validation agent for a federal library. "
    "Given a record summary, decide one action: accept, enrich, escalate, or reject. "
    "Escalate anything sensitive/restricted or low-confidence. "
    "Respond ONLY as JSON: {\"action\":..., \"reason\":..., \"confidence\":0-1}."
)


class RecordsAgent:
    def __init__(self, llm: BaseLLM | None = None, confidence_threshold: float = 0.7):
        self.llm = llm or get_llm()
        self.threshold = confidence_threshold

    def process(self, record: IntakeRecord) -> ProcessedRecord:
        trace: list[str] = []

        # 1) Deterministic validation (tool call)
        issues: list[ValidationIssue] = T.validate_schema(record)
        trace.append(f"validate_schema -> {len(issues)} issue(s)")

        # 2) Autonomous repair/enrichment: the agent chooses tools to fix what it can
        enriched = dict(vars(record))
        repaired = self._attempt_repairs(record, issues, enriched, trace)

        # 2b) Re-validate the repaired record so fixed fields no longer count as errors
        if repaired:
            issues = T.validate_schema(IntakeRecord(**enriched))
            trace.append(f"re-validate after repair -> {len(issues)} issue(s)")

        # 3) Classification (tool call)
        rtype, rule_conf = T.classify_by_rules(record)
        trace.append(f"classify_by_rules -> {rtype.value} (conf={rule_conf:.2f})")

        # 4) Hard policy gate BEFORE trusting the model: sensitive data => human
        if (record.classification or "").upper() == "RESTRICTED":
            trace.append("policy: RESTRICTED -> force escalation")
            return self._escalate(record, rtype, rule_conf, trace, issues,
                                  "Restricted classification requires human review")

        # 5) Unresolved errors => escalate (don't auto-file bad data)
        errors = [i for i in issues if i.severity == "error"]
        if errors:
            trace.append(f"unresolved errors={len(errors)} -> escalate")
            return self._escalate(record, rtype, rule_conf, trace, issues,
                                  f"{len(errors)} unresolved validation error(s)")

        # 6) LLM judgment for the ambiguous middle
        summary = self._summarize(record, rtype, rule_conf)
        verdict = self.llm.complete(SYSTEM_PROMPT, summary).json()
        action = verdict.get("action", "escalate")
        conf = float(verdict.get("confidence", rule_conf))
        trace.append(f"llm -> action={action} conf={conf:.2f}")

        # 7) Confidence gate: the agent escalates itself when unsure
        if conf < self.threshold or action == "escalate":
            return self._escalate(record, rtype, conf, trace, issues,
                                  verdict.get("reason", "Low confidence"))

        # 8) Autonomous terminal action: file the clean/enriched record (tool call)
        T.file_record(record.record_id, enriched)
        decision = Decision.ENRICHED if repaired else Decision.ACCEPTED
        trace.append(f"file_record -> {decision.value}")
        return ProcessedRecord(
            record_id=record.record_id, decision=decision, record_type=rtype,
            confidence=conf, fields=enriched, issues=issues, trace=trace,
        )

    # -- internal helpers -------------------------------------------------------
    def _attempt_repairs(self, record, issues, enriched, trace) -> bool:
        repaired = False
        for issue in issues:
            if issue.field == "received_date" and record.received_date:
                fixed = T.normalize_date(record.received_date)
                if fixed:
                    enriched["received_date"] = fixed
                    trace.append(f"normalize_date -> {fixed}")
                    repaired = True
            if issue.field == "title" and not record.title:
                guess = T.extract_title(record.raw_text)
                if guess:
                    enriched["title"] = guess
                    trace.append(f"extract_title -> '{guess}'")
                    repaired = True
        return repaired

    def _summarize(self, record, rtype, conf) -> str:
        return (
            f"record_id: {record.record_id}\n"
            f"title: {record.title or 'NONE'}\n"
            f"type: {rtype.value} (rule_conf={conf:.2f})\n"
            f"classification: {record.classification or 'NONE'}\n"
            f"creator: {record.creator or 'NONE'}\n"
            f"text: {record.raw_text[:200]}"
        )

    def _escalate(self, record, rtype, conf, trace, issues, reason) -> ProcessedRecord:
        return ProcessedRecord(
            record_id=record.record_id, decision=Decision.ESCALATED,
            record_type=rtype, confidence=conf, issues=issues, trace=trace,
            escalation_reason=reason,
        )
