# Agentic Records Intake & Validation

An **agentic AI + RPA** system that autonomously ingests, validates, repairs, and files
records — escalating to a human only when confidence is low or policy requires it.
It models the UiPath Orchestrator / REFramework pattern in runnable, license-free
Python, so the full workflow executes on any machine with **zero setup, no API key,
and no UiPath license**.

Built to mirror federal records-automation work: document-heavy intake, strict
validation, sensitive-data handling, and a full audit trail.

---

## What makes it "agentic"

This isn't a linear script. For each record the agent:

1. **Validates** the record against schema/business rules (tool call).
2. **Autonomously repairs and enriches** — it chooses tools to normalize dates,
   recover missing titles, etc., then re-validates its own work.
3. **Classifies** the record type.
4. **Applies a policy gate** — anything restricted/sensitive is escalated, never
   auto-filed.
5. **Consults an LLM** for the ambiguous middle cases rules can't resolve.
6. **Applies a confidence gate** — it escalates *itself* to a human when unsure.
7. **Takes a terminal action** — files the clean/enriched record, or routes it to
   the human review queue.

Autonomy is **bounded on purpose**: the agent knows what it may not decide alone.
Every decision carries an ordered `trace` for audit.

## Agentic AI, done safely

- **Human-in-the-loop:** confidence threshold + sensitive-data policy force review.
- **LLM with offline mock fallback:** set `OPENAI_API_KEY` for live calls; otherwise
  a deterministic `MockLLM` runs so the project works offline and in CI.
- **Deterministic tools:** side effects live in small, tested functions — the LLM
  decides *what* to do; the tools do it predictably.

## Run it

```bash
python src/run_pipeline.py
```

Example output:

```
=== Agentic Records Automation: run complete ===
processed=5 successful=3 escalated=2 failed=0 review_queue=2

[HUMAN REVIEW] R-1003: Restricted classification requires human review
[HUMAN REVIEW] R-1004: Insufficient signal to classify confidently.

LLM backend: MockLLM (offline mock)
```

## Test it

```bash
pip install pytest
pytest -q
```

Covers accept/enrich/escalate paths, tool-based repair, policy and confidence
gates, audit trace, and the Orchestrator queue's batch + retry behavior.

## Project structure

```
src/
├── agent/
│   ├── agent.py        # the agentic core: reasoning loop, gates, escalation
│   └── llm.py          # LLM client with offline mock fallback
├── orchestrator/
│   └── queue.py        # UiPath Orchestrator-style transactional queue + retry
├── tools/
│   └── tools.py        # deterministic tools the agent invokes
├── models/
│   └── records.py      # domain models (IntakeRecord, ProcessedRecord, ...)
└── run_pipeline.py     # entry point
tests/                  # agent + orchestrator test suites
docs/
├── architecture.md     # agentic loop diagram + design rationale
└── uipath-mapping.md   # how each piece maps to a real UiPath solution
```

## Relationship to UiPath

This repo demonstrates the **architecture and decision logic** of an agentic RPA
solution in a form anyone can run and review. `docs/uipath-mapping.md` maps every
component to its UiPath production equivalent (Orchestrator queues, REFramework,
Document Understanding, AI Center, Action Center).

## Author

**Stanislav Kisiev** — Senior SDET / Automation Engineer (Test Automation, RPA & Agentic AI)
