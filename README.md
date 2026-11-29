# PJ4 — Enterprise AI Agent | Human-in-the-Loop EDA Operations

An interview-oriented prototype of an engineering operations agent built directly on the OpenAI Responses API. It reads a fictional EDA troubleshooting runbook, proposes a support ticket, and waits for explicit operator approval before creating a local simulated ticket. No external ticketing service is contacted.

## Architecture

```mermaid
flowchart TD
    U[Operator question] --> C[Bounded context and persistent history]
    C --> A[OpenAI Responses API]
    A --> T[Allowlisted tool dispatcher]
    T --> R[Read example runbook]
    T --> P[Persist pending proposal]
    R --> A
    P --> A
    A --> O[Answer and pending proposal IDs]
    O --> H{Operator decision via CLI}
    H -->|Approve| X[Transactional local ticket creation]
    H -->|Reject| Y[Mark rejected]
    P --> D[(SQLite state and audit)]
    X --> D
    Y --> D
```

## Features

- Direct OpenAI SDK, strict tool schemas and bounded iterative function calling.
- Tool allowlist and application-side argument validation.
- Human-in-the-loop workflow: the model cannot approve or reject a ticket.
- SQLite persistence for proposals, decisions, simulated tickets and conversation history.
- Transactional approval and idempotency for repeated approvals and identical tool-call IDs.
- Audit events for proposals, decisions and successful tool dispatch.
- Session-scoped lookup and decision checks.
- Byte-based input budget, turn eviction, output token limit and API-reported input token usage.
- SDK request timeout and limited retries.
- Eight offline unit tests (no API key needed).

## Files and recommended reading order

1. `requirements.txt` — OpenAI SDK dependency.
2. `cli.py` — entry point, session selection and operator commands.
3. `agent.py` — SQLite store, tool definitions, dispatcher, agent loop and execution limits.
4. `test_agent.py` — mocked model responses and real SQLite state tests.

## Quick start

Python 3.10+. Install dependencies; set `OPENAI_API_KEY` securely in the shell or Codespaces secrets. Optionally set `OPENAI_MODEL` to a compatible Responses API model (default `gpt-4.1-mini`). Never commit credentials. Run each command from the repository root:

```bash
python -m pip install -r requirements.txt
python cli.py --session demo ask "Please inspect a timing violation and propose a troubleshooting ticket."
python cli.py --session demo pending
```

Copy a real pending proposal ID shown by the CLI. Review its title and details before deciding. To approve or reject:

```bash
python cli.py --session demo approve PROPOSAL_ID
# Or, for a different pending proposal:
python cli.py --session demo reject PROPOSAL_ID
python cli.py --session demo audit
```

Replace `PROPOSAL_ID` with the returned ID. An approved proposal creates one simulated SQLite ticket; repeated approval returns the same ticket ID. Rejecting creates no ticket. The model's natural-language answer is not the source of truth for approval state; the operator must inspect the database-backed CLI output.

## Tests

```bash
python -m unittest -v test_agent
```

Eight tests cover pending-vs-executed separation, durable and idempotent approval, rejection, session scoping, proposal deduplication, blocked model approval, mocked multi-step orchestration and limits.

## Limitations

This is a local prototype, not a production enterprise deployment. The CLI assumes a trusted local operator with OS-level database access. Session names are not authentication or authorization. There is no remote ticket connector, distributed worker, encrypted database, network service, role-based access control, or tamper-resistant audit store. Idempotency deduplicates identical tool-call IDs, not semantically identical proposals across separate model responses. Concurrent approvals are serialized by SQLite; concurrent conversation turns are not serialized. The context guard is measured in UTF-8 bytes rather than exact model tokens. The agent uses iterative model-selected tools rather than a separate explicit task planner; there is no automatic failed-workflow resumption. A failed generation may leave a pending draft; operators can inspect or reject it. Live model calls, model compatibility, and end-to-end behavior require separate verification with a valid API key; document and question content may be transmitted to OpenAI. Do not enter confidential engineering information.
