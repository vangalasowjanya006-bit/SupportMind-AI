# SupportMindAI

### AI-Powered Financial Customer Support Platform

**Live Demo:** https://supportmind-ai-1.onrender.com

SupportMindAI is an AI-powered financial customer support platform that helps customers raise complaints, track support cases, and receive policy-based assistance. It helps administrators investigate customer issues using relevant financial records and AI-generated recommendations while keeping final decisions under human control.

## 1. Overview

SupportMindAI brings customers, support administrators, financial records, and AI assistance together in one platform.

Customers can interact with an AI Assistant, raise support cases, and track their progress. Administrators can review complaints, examine relevant financial evidence, retrieve applicable policies, and make informed decisions with AI assistance.

The platform uses Retrieval-Augmented Generation (RAG) to provide policy-grounded responses and recommendations.

**Core principle:** AI assists with investigation and recommendations. Administrators retain final authority over support decisions.

## 2. Key Features

**Customer Portal**
- Secure registration, login, and profile management.
- AI assistant for financial support queries.
- Raise and track support cases with status updates.
- Case conversations and notifications.

**Admin Portal**
- Support dashboard, inbox, and customer lookup.
- AI-powered case analysis with relevant financial records.
- Policy-based recommendations and audit history.
- Approve, reject, request info, or escalate cases.
- Knowledge Base management.

**AI Capabilities**
- Case-aware, RAG-grounded responses.
- Relevant transaction and account evidence filtering.
- Verified facts vs. customer claim separation.
- Advisory recommendations under human control.

## 3. Application Screenshots

### Customer Dashboard
![SupportMindAI Customer Dashboard](screenshots/customer-dashboard.png)

### Admin Case Detail – AI Analysis
![SupportMindAI Admin Case Detail](screenshots/admin-case-detail.png)

## 4. Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| Database | PostgreSQL, pgvector |
| AI Orchestration | LangGraph |
| LLM | Google Gemini with fallback support |
| RAG & Embeddings | LangChain, Gemini Embeddings |
| Authentication | JWT, Role-Based Access Control |
| Infrastructure | Docker, Docker Compose, Nginx |

## 5. Project Structure

```text
SupportMindAI/
│
├── backend/              # FastAPI backend and AI services
├── frontend/             # React and TypeScript application
├── knowledge_base/       # Financial support policy documents
├── docs/                 # Project documentation and testing guide
├── screenshots/          # Application screenshots
├── backups/              # Local demo backup files
│
├── docker-compose.yml    # Docker services configuration
├── .env.example          # Environment configuration template
├── .gitignore
└── README.md
```

## 6. Getting Started

### Prerequisites

- Python
- Node.js and npm
- Docker Desktop
- Google Gemini API key

### Setup

**1. Clone the repository**

```bash
git clone https://github.com/Byusa/Enterprise-Agentic-Support.git
cd Enterprise-Agentic-Support
```

**2. Configure environment variables**

Create your local `.env` file using `.env.example`.

Add the required database credentials, Gemini API configuration, and securely generated application secrets.

Never commit your `.env` file.

**3. Start the application**

```bash
docker compose up --build -d
```

Verify the containers are running:

```bash
docker compose ps
```

Follow the actual repository startup and migration configuration if additional initialization steps are required.

**4. Access the application**

| Service | URL |
|---|---|
| Application | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |

PostgreSQL is exposed on host port `5433` in the local Docker configuration.

## 7. Demo Access

Use the **Testing Guide** inside the application to walk through the five synthetic financial support scenarios. Demo account and credential APIs remain disabled in production.

**Admin Demo Account (Local Demo Only — Synthetic Data)**

| Field | Value |
|---|---|
| Email | `admin@supportmind.demo` |
| Password | `admin@supportmind.password` |

> **Local Demo Only:** These credentials apply strictly to local Docker / synthetic testing. Production admin credentials are configured independently through Render environment variables using a different password and are never exposed through the application or APIs.

## 8. Testing Guide

The project includes a User Acceptance Testing (UAT) guide with five scenarios covering failed UPI payments, refunds, duplicate payments, loan/EMI issues, and suspicious transactions.

See [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) for the testing steps and expected results.

## 9. Security & Access Control

- JWT-based authentication.
- Role-based customer and administrator access.
- Customer-specific financial data isolation.
- Protected API endpoints.
- Secure environment-based configuration.
- AI recommendations remain advisory; final decisions are made by administrators.
