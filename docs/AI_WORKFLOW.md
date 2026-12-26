# AI Workflow Architecture

Enterprise Agentic Support uses **three focused, understandable AI components** orchestrated with **LangGraph** and grounded by **PostgreSQL + pgvector RAG**.

## Component 1: Customer Support Assistant

- **Purpose:** Optional customer-facing self-service chat (`/assistant`).
- **Responsibilities:**
  - Understands natural-language customer questions.
  - Retrieves relevant policy chunks via `pgvector` semantic similarity search (`gemini-embedding-001`, 384 dims).
  - Generates grounded responses citing actual policy sources.
  - Preserves multi-turn conversation history in PostgreSQL.
  - Handles unknown/missing-policy queries safely without inventing rules.
- **Safety Boundary:** Cannot create, approve, reject, or resolve formal support cases automatically. Customers explicitly click **Convert to Case** when they want a formal ticket.

## Component 2: Case Analysis Agent

- **Purpose:** Structured investigation of formal support cases for administrators.
- **Responsibilities:**
  - Summarizes the customer complaint.
  - Predicts category and priority classification.
  - Identifies probable root cause.
  - Separates **verified database facts** from **customer claims**.
  - Flags **missing information** and **risk indicators**.
  - Retrieves relevant company policy context through RAG and read-only FastMCP tools (`customer_lookup`, `policy_search`, `support_case_lookup`).

## Component 3: Recommendation Agent

- **Purpose:** Produces an advisory resolution proposal from the Case Analysis output.
- **Possible Recommendations:**
  - `recommend_approval`
  - `request_more_information`
  - `escalate_for_human_review`
  - `no_action_required`
- **Outputs:** Structured Pydantic JSON persisted to `ai_recommendations` with reasoning, evidence citations, uncertainty note, confidence score, and suggested draft reply.

## Human-in-the-Loop Guarantee

AI recommendations are strictly **advisory**. Final decisions (Approve, Reject with reason, Request Info, Escalate, Resolve) require explicit administrator action and are logged permanently in `audit_events`.

## LLM Provider & Failover

- Configured via environment variables (`LLM_PROVIDER=gemini`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL=gemini-3.5-flash-lite`, `LLM_TIMEOUT_SECONDS=15`).
- Zero OpenAI dependency.
- Automatic failover prevents transient 503/504 errors from stalling support workflows.
