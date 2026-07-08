# UiPath Implementation Mapping

This repository demonstrates the *design* of an agentic RPA solution in runnable,
license-free Python. In production the same architecture is delivered on UiPath;
the mapping below shows how each concept translates.

| This repo (Python)                     | UiPath production equivalent                                   |
|----------------------------------------|----------------------------------------------------------------|
| `OrchestratorQueue`                    | UiPath **Orchestrator** queue (transactions)                   |
| `QueueItem` / retry logic              | **REFramework** transaction loop with retry & `SystemException`|
| `RecordsAgent.process`                 | **Agentic workflow** (UiPath Agents / Autopilot) invoking activities |
| `tools.py` functions                   | Reusable **activities / library** components                   |
| `validate_schema`, `classify_by_rules` | Business-rule activities + **Document Understanding** classifier|
| `normalize_date`, `extract_title`      | Data-repair activities / **DU** field extraction               |
| LLM judgment step                      | **AI Center** / LLM connector for the ambiguous middle         |
| Confidence + policy gates              | **Action Center** human-in-the-loop tasks                      |
| `trace` audit list                     | Orchestrator logs + transaction status for auditability        |
| Config reference data (creators, etc.) | Orchestrator **Assets** / Config file                          |

## REFramework parallels

- **Initialization** → load reference data / assets (here: constants in `tools.py`).
- **Get Transaction Data** → `OrchestratorQueue.run` pulls the next item.
- **Process Transaction** → `RecordsAgent.process`.
- **End Process** → `RunReport` summary + review queue handoff.
