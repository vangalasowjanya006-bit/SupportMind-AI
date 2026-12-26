"""Idempotent initialization command for knowledge-base policies and optional admin account.

IMPORTANT: Does NOT create fake customers, fake transactions, fake conversations,
fake approvals, or fake support cases. Only indexes the policy documents in
knowledge_base/ and ensures an admin user exists when DEMO_ADMIN_EMAIL and
DEMO_ADMIN_PASSWORD are provided in `.env`.

Usage (from backend/):
    python -m app.database.seed
"""

import os
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, get_settings
from app.core.security import hash_password
from app.database.session import Base, SessionLocal, ensure_pgvector_extension, get_engine
from app.models import KnowledgeDocument, User
from app.rag.parser import extract_text_from_bytes
from app.services.knowledge_service import index_document_content


def seed_database(db: Session) -> dict:
    settings = get_settings()

    # 1. Ensure admin user exists ONLY if explicitly configured via environment variables
    # Never overwrite an existing admin account's password.
    admin_created = False
    admin_email = (os.getenv("ADMIN_EMAIL") or settings.demo_admin_email).strip().lower()
    admin_password = (os.getenv("ADMIN_PASSWORD") or settings.demo_admin_password).strip()
    if settings.app_env.lower() == "production" and admin_password == "admin@supportmind.password":
        raise RuntimeError(
            "Refusing to seed production admin with the local demo password. "
            "Set a distinct strong DEMO_ADMIN_PASSWORD (or ADMIN_PASSWORD) in Render environment variables."
        )
    if admin_email and admin_password:
        existing_admin = db.scalar(select(User).where(User.email == admin_email))
        if existing_admin is None:
            db.add(
                User(
                    user_id="USR-ADMIN-001",
                    email=admin_email,
                    full_name="Support Admin",
                    password_hash=hash_password(admin_password),
                    role="admin",
                    customer_id=None,
                    is_active=True,
                )
            )
            db.flush()
            admin_created = True

    # 2. Index the real company policy documents in knowledge_base/
    docs_indexed = 0
    kb_root = PROJECT_ROOT / "knowledge_base"
    seed_files = [
        (kb_root / "policies" / "refund_policy.md", "Refund Policy", "Refunds", "DOC-POL-REFUND"),
        (kb_root / "policies" / "billing_policy.md", "Billing Policy", "Billing", "DOC-POL-BILLING"),
        (kb_root / "policies" / "account_policy.md", "Account Policy", "Account", "DOC-POL-ACCOUNT"),
        (kb_root / "policies" / "technical_support_policy.md", "Technical Support Policy", "Technical", "DOC-POL-TECH"),
        (kb_root / "policies" / "escalation_policy.md", "Escalation Policy", "Escalation", "DOC-POL-ESC"),
        (kb_root / "sample_documents" / "customer_faq.txt", "Customer FAQ", "General", "DOC-FAQ-001"),
    ]
    for path, title, category, doc_id in seed_files:
        if not path.exists():
            continue
        existing_doc = db.scalar(
            select(KnowledgeDocument).where(KnowledgeDocument.document_id == doc_id)
        )
        if existing_doc:
            continue
        raw_bytes = path.read_bytes()
        text_content, file_type = extract_text_from_bytes(
            path.name, raw_bytes, settings.max_upload_bytes
        )
        doc = KnowledgeDocument(
            document_id=doc_id,
            title=title,
            filename=path.name,
            category=category,
            file_type=file_type,
            file_size_bytes=len(raw_bytes),
            storage_path=str(path),
            raw_content=text_content,
            status="pending",
            uploaded_by=admin_email or "system",
        )
        db.add(doc)
        db.flush()
        index_document_content(db, doc)
        docs_indexed += 1

    db.commit()
    return {
        "admin_created": admin_created,
        "documents_indexed_now": docs_indexed,
        "note": "No fake customers, transactions, conversations, or support cases were created.",
    }


def main() -> None:
    ensure_pgvector_extension()
    Base.metadata.create_all(bind=get_engine())
    db = SessionLocal()
    try:
        summary = seed_database(db)
        print("Initialization completed:", summary)
    finally:
        db.close()


if __name__ == "__main__":
    main()
