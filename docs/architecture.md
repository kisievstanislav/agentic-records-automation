# Architecture

## Agentic loop

```
                          ┌─────────────────────────────────────────────┐
                          │              RecordsAgent.process             │
                          │                                               │
  IntakeRecord  ─────────▶│  1. validate_schema (tool)                    │
  (from queue)            │  2. autonomous repair  ──▶ normalize_date     │
                          │                            extract_title      │
                          │  2b. re-validate repaired record              │
                          │  3. classify_by_rules (tool)                  │
                          │  4. POLICY GATE: restricted ──▶ escalate      │
                          │  5. unresolved errors ──▶ escalate            │
                          │  6. LLM judgment (mock or live)               │
                          │  7. CONFIDENCE GATE: < threshold ─▶ escalate  │
                          │  8. file_record (tool) ──▶ ACCEPTED/ENRICHED  │
                          └───────────────┬───────────────┬───────────────┘
                                          │               │
                                  ACCEPTED/ENRICHED     ESCALATED
                                          │               │
                                          ▼               ▼
                                  repository://       Human review queue
```

## Why this is "agentic," not a script

- **Autonomy:** the agent chooses which tools to call and in what order to repair
  and enrich each record, rather than following a fixed linear procedure.
- **Judgment:** an LLM resolves the ambiguous middle cases that rules can't.
- **Bounded autonomy / human-in-the-loop:** a confidence threshold and an explicit
  sensitive-data policy force escalation for the cases that matter — the agent
  knows what it is *not* allowed to decide alone.
- **Auditability:** every record carries an ordered `trace` of the steps and tool
  calls that produced its decision.

## Orchestration

`OrchestratorQueue` models the UiPath Orchestrator pattern: a transactional work
queue processed by a worker (the "robot"), with bounded retry on transient
failure and a separate human-review queue for escalations.
