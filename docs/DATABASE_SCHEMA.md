# Database Schema Overview

- **Engine:** PostgreSQL 16 + `pgvector`
- **Database Name:** `supportmind_ai`
- **Container:** `eas-postgres` (internal port `5432`, Windows host port `5433`)
- **Migrations:** Alembic (`0001_initial_schema` → `0002_case_management_fields` → `0003_complete_product_schema` → `0004_product_scope_and_datasets`)

## Core Active Tables

| Table | Purpose | Data Source Tracking |
|---|---|---|
| `users` | Authenticated customer & admin accounts (bcrypt password hashes) | Real / Admin |
| `customers` | Customer profiles, plans, statuses | `data_source` (`real` / `synthetic`) |
| `support_cases` | Formal tickets with `issue_category`, `issue_type`, `priority`, `status`, `admin_decision` | `data_source` |
| `conversations` | Persistent chat threads (AI Assistant and support cases) | `data_source` |
| `messages` | Ordered messages (`customer`, `assistant`, `admin`, `system`) | `data_source` |
| `ai_recommendations` | Persisted Case Analysis + Recommendation outputs (root cause, claims, verified facts, missing info, risks, uncertainty) | `data_source` |
| `approvals` | Workflow approval records and reviewer audit notes | `data_source` |
| `knowledge_documents` | Uploaded policy/FAQ metadata and indexing status | Policy docs |
| `document_chunks` | Chunked document text + `vector(384)` pgvector embeddings | Policy chunks |
| `notifications` | Real user-targeted updates (replies, status changes, case creation) | `data_source` |
| `workflow_events` | Stage-by-stage LangGraph execution history | Event log |
| `audit_events` | Immutable security, case, recommendation, and approval audit trail | Audit log |
| `action_executions` | Idempotent execution records | Execution log |
| `public_complaints` | Cleaned customer-support records from verified public dataset (Bitext, `CDLA-Sharing-1.0`) | `public_dataset` |

## Legacy Out-of-Scope Tables (Retained Safely, Not Dropped)

The following payment-oriented tables from an earlier phase remain intact in PostgreSQL to avoid destructive schema changes, though payment workflows and UI navigation have been removed from the product scope:

- `transactions`
- `refund_requests`
- `payment_webhook_events`

## Security Guarantees

- Password hashes (`users.password_hash`), secrets, JWT tokens, and raw vector arrays (`document_chunks.embedding`) are strictly excluded from the Admin Database Explorer API.
- All customer queries filter strictly by authenticated `user.customer_id`.
