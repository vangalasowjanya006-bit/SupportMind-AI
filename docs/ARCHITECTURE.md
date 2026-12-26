# System Architecture

Enterprise Agentic Support is an AI-powered customer support and decision-assistance platform designed with a clean, maintainable 3-tier architecture suitable for a B.Tech final-year major project and portfolio demonstration.

## High-Level Flow

```text
React + TypeScript + Vite (Nginx :3000)
        │  /api, /health, /ready
        ▼
FastAPI Backend (:8000)
  ├── Authentication & RBAC (JWT + bcrypt)
  ├── Support Case & Notification Services
  ├── LangGraph Orchestrator (3 logical AI components)
  ├── FastMCP Read-Only Lookup Tools
  ├── pgvector Semantic RAG Retrieval
  └── SQLAlchemy + Alembic ORM
        │
        ▼
PostgreSQL 16 + pgvector (Docker internal :5432 / Host :5433)
```

## Portal Separation

### Customer Portal (5 Main Sections)
1. **Dashboard** — Personal KPIs, recent support activity, latest notifications, quick case creation.
2. **My Support Cases** — Create cases (subject, category, issue type, priority, description), search/filter, conversation threads, AI analysis summary, status history.
3. **AI Assistant** — Optional policy-grounded chat with citations and explicit Convert-to-Case action.
4. **Notifications** — Real persisted case creation, reply, status, and resolution updates.
5. **My Profile** — View and update permitted customer account fields.

### Admin Portal (7 Main Sections)
1. **Dashboard** — Live PostgreSQL KPIs, category/priority/status charts, monthly trends, pending decisions, recent audit activity.
2. **Support Inbox** — All customer cases with filtering, assignment, status/priority management, replies, and AI analysis triggers.
3. **Customers** — Real and clearly labelled synthetic customer profiles with full support history.
4. **AI Insights** — Structured case analyses: summary, category, priority, root cause, verified info vs claims, missing info, risks, uncertainty, recommended resolution.
5. **Approvals** — Human-in-the-loop review queue (Approve, Reject with reason, Request Info, Escalate).
6. **Knowledge Base** — Document upload, chunking, embedding, indexing status, re-index, delete, and search.
7. **Reports & Settings** — Tabbed workspace containing Performance Reports + Bitext public dataset summary, Audit History, read-only Database Explorer, and System Settings.

## Port Separation Safety

Windows hosts PostgreSQL 18 on port `5432` for unrelated local databases (`commercelens`, `marketpulse`). Docker's `eas-postgres` container maps host port **`5433`** to container port **`5432`**, preventing port collisions while keeping internal Docker networking (`postgres:5432`) unchanged.
