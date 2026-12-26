# Datasets & Provenance

Enterprise Agentic Support maintains strict separation between **real user accounts**, **synthetic demo records**, and **public historical complaint data**.

## 1. Synthetic Demonstration Dataset (`data_source = 'synthetic'`)

Generated deterministically and idempotently by `backend/app/database/seed_synthetic.py`:

- **50 distinct synthetic customers** (`SYN-C001` .. `SYN-C050`) using reserved `@example.com` / `@example.org` domains and fictional names.
- **50 distinct support cases** (`SYN-CASE-001` .. `SYN-CASE-050`) across 11 categories: Account Access, Login Problems, Password Reset, Technical Issues, Subscription Enquiries, Billing Support, Refund-Related Complaints, Product or Service Complaints, Delivery or Service Delays, Account Verification, and General Enquiries.
- **45 multi-turn conversations** (`SYN-CONV-001` .. `SYN-CONV-045`) and **~150 messages**.
- **50 structured AI recommendations** (`SYN-REC-001` .. `SYN-REC-050`), all marked `pending_review` and `data_source='synthetic'` (no fabricated human admin approval history).
- **50 admin notifications**, **50 workflow events**, and **50 audit events**.
- Zero fake payment transactions are generated.

Re-run safely anytime (0 duplicates):

```bash
docker compose exec -T backend python -m app.database.seed_synthetic
```

## 2. Public Historical Dataset (`data_source = 'public_dataset'`)

Stored in a dedicated `public_complaints` table — never mixed with registered customers.

- **Dataset Name:** Bitext Customer Support Dataset (`bitext/Bitext-customer-support-llm-chatbot-training-dataset`)
- **Publisher:** Bitext (via Hugging Face Hub)
- **Official Source URL:** `https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset`
- **API Endpoint Used:** `https://datasets-server.huggingface.co/rows`
- **License:** `CDLA-Sharing-1.0` (Community Data License Agreement – Sharing, Version 1.0)
- **Imported Sample Count:** **100** cleaned records (`BITEXT-0` .. `BITEXT-99`), downloaded `2026-12-26`
- **Importer Script:** `backend/app/database/import_public_dataset.py`
- **Fields Stored:** `source_record_id`, `dataset_name`, `publisher`, `source_url`, `license`, `product_category`, `sub_issue`, `complaint_text`, `company_response`, `submitted_date`, `data_source`, `downloaded_at`
- **Note:** CFPB Consumer Complaint API returned HTTP `403 Forbidden` to automated clients, so we integrated Bitext Customer Support (`CDLA-Sharing-1.0`) directly from the open Hugging Face Datasets Server REST API — even better aligned with SaaS customer-support categories & intents.
- **Limitations:** Sample slice contains 100 instruction-response pairs intended for classification/evaluation and reporting, not active registered customers.

Re-run safely anytime (idempotent by `source_record_id`):

```bash
docker compose exec -T backend python -m app.database.import_public_dataset
```
