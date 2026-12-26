import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["EMBEDDING_PROVIDER"] = "local"
os.environ["LLM_PROVIDER"] = "gemini"
os.environ["GEMINI_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-for-hs256-unit-tests-32b"

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.database.session import Base, get_engine, get_session_factory, reset_engine
from app.main import create_app
from app.models import Customer, KnowledgeDocument, Transaction, User
from app.services.knowledge_service import index_document_content


@pytest.fixture()
def db_session():
    get_settings.cache_clear()
    reset_engine("sqlite:///:memory:")
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    session = get_session_factory()()

    now = datetime.now(timezone.utc)

    # Customers
    alice = Customer(
        customer_id="C1001",
        name="Alice Smith",
        email="alice@example.com",
        plan="Pro Monthly",
        status="active",
    )
    bob = Customer(
        customer_id="C1002",
        name="Bob Carter",
        email="bob@example.com",
        plan="Enterprise Annual",
        status="active",
    )
    carol = Customer(
        customer_id="C1003",
        name="Carol Mendez",
        email="carol@example.com",
        plan="Starter Monthly",
        status="active",
    )
    empty_user = Customer(
        customer_id="C1005",
        name="Eve NoTx",
        email="eve@example.com",
        plan="Free Trial",
        status="active",
    )
    session.add_all([alice, bob, carol, empty_user])
    session.flush()

    # Transactions
    session.add_all([
        # Alice: duplicate completed subscription charges <= $100
        Transaction(
            transaction_id="T1001",
            customer_db_id=alice.id,
            amount=Decimal("49.99"),
            currency="USD",
            transaction_type="subscription",
            description="Pro Monthly",
            status="completed",
            created_at=now - timedelta(hours=5),
        ),
        Transaction(
            transaction_id="T1002",
            customer_db_id=alice.id,
            amount=Decimal("49.99"),
            currency="USD",
            transaction_type="subscription",
            description="Pro Monthly",
            status="completed",
            created_at=now - timedelta(hours=3),
        ),
        # Bob: duplicate completed > $100 (requires human approval)
        Transaction(
            transaction_id="T2001",
            customer_db_id=bob.id,
            amount=Decimal("150.00"),
            currency="USD",
            transaction_type="subscription",
            description="Enterprise Seat Pack",
            status="completed",
            created_at=now - timedelta(hours=6),
        ),
        Transaction(
            transaction_id="T2002",
            customer_db_id=bob.id,
            amount=Decimal("150.00"),
            currency="USD",
            transaction_type="subscription",
            description="Enterprise Seat Pack",
            status="completed",
            created_at=now - timedelta(hours=4),
        ),
        # Carol: 1 completed + 1 pending (NOT duplicate!)
        Transaction(
            transaction_id="T3001",
            customer_db_id=carol.id,
            amount=Decimal("29.00"),
            currency="USD",
            transaction_type="subscription",
            description="Starter Monthly",
            status="completed",
            created_at=now - timedelta(hours=4),
        ),
        Transaction(
            transaction_id="T3002",
            customer_db_id=carol.id,
            amount=Decimal("29.00"),
            currency="USD",
            transaction_type="subscription",
            description="Starter Monthly Hold",
            status="pending",
            created_at=now - timedelta(hours=3),
        ),
    ])

    # Users
    session.add_all([
        User(
            user_id="USR-ADMIN",
            email="admin@test.local",
            full_name="Test Admin",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
            customer_id=None,
        ),
        User(
            user_id="USR-ALICE",
            email="alice@example.com",
            full_name="Alice Smith",
            password_hash=hash_password("CustomerPass123!"),
            role="customer",
            customer_id="C1001",
        ),
        User(
            user_id="USR-BOB",
            email="bob@example.com",
            full_name="Bob Carter",
            password_hash=hash_password("CustomerPass123!"),
            role="customer",
            customer_id="C1002",
        ),
        User(
            user_id="USR-EVE",
            email="eve@example.com",
            full_name="Eve NoTx",
            password_hash=hash_password("CustomerPass123!"),
            role="customer",
            customer_id="C1005",
        ),
    ])

    # Knowledge Base docs
    refund_doc = KnowledgeDocument(
        document_id="DOC-REFUND",
        title="Refund Policy",
        filename="refund_policy.md",
        category="Refunds",
        file_type="md",
        file_size_bytes=400,
        raw_content=(
            "# Refund Policy\n\n"
            "Two completed charges with the same amount and type within 72 hours are duplicate charges "
            "eligible for refund within 30 days. Refunds up to $100 may be auto-approved in simulated mode. "
            "Refunds exceeding $100 strictly require human manager approval."
        ),
        status="pending",
        uploaded_by="admin@test.local",
    )
    billing_doc = KnowledgeDocument(
        document_id="DOC-BILLING",
        title="Billing Policy",
        filename="billing_policy.md",
        category="Billing",
        file_type="md",
        file_size_bytes=300,
        raw_content=(
            "# Billing Policy\n\n"
            "Pending charges represent temporary bank authorization holds and typically clear within "
            "3 to 5 business days. Failed attempts are not settled charges."
        ),
        status="pending",
        uploaded_by="admin@test.local",
    )
    session.add_all([refund_doc, billing_doc])
    session.flush()
    index_document_content(session, refund_doc)
    index_document_content(session, billing_doc)
    session.commit()

    yield session

    session.close()
    engine.dispose()


@pytest.fixture()
def client(db_session):
    app = create_app()
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def admin_headers(db_session):
    token, _ = create_access_token(subject="USR-ADMIN", role="admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def alice_headers(db_session):
    token, _ = create_access_token(subject="USR-ALICE", role="customer", customer_id="C1001")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def bob_headers(db_session):
    token, _ = create_access_token(subject="USR-BOB", role="customer", customer_id="C1002")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def eve_headers(db_session):
    token, _ = create_access_token(subject="USR-EVE", role="customer", customer_id="C1005")
    return {"Authorization": f"Bearer {token}"}
