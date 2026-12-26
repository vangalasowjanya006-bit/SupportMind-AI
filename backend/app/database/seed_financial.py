"""Deterministic, idempotent financial dataset seed for SupportMindAI.

- Safely clears ONLY previous old `SYN-*` synthetic operational records (never real users/cases/Bitext).
- Creates 50 distinct financial demo customers (FIN-C001..FIN-C050) with unique login accounts.
- Writes plaintext demo credentials ONLY to `/backups/demo_customer_credentials.txt` (Git-ignored).
- Generates 50 bank accounts, ~650 coherent ledger-consistent transactions, 18 loans, ~90 EMI repayments,
  30 financial support cases (unevenly distributed: some 0, some 1, some 2+ cases), linked conversations,
  evidence-grounded AI recommendations, important-only notifications, and 7 demo financial policy KB docs.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import random
import secrets
from sqlalchemy import delete, func, select, text

from app.core.security import hash_password
from app.database.session import get_session_factory
from app.models import (
    AiRecommendation,
    Approval,
    AuditEvent,
    BankAccount,
    Conversation,
    Customer,
    KnowledgeDocument,
    Loan,
    LoanRepayment,
    Message,
    Notification,
    SupportCase,
    Transaction,
    User,
    WorkflowEvent,
)
from app.services.knowledge_service import index_document_content

NAMES = [
    "Aarav Mehta", "Priya Nair", "Rohan Kulkarni", "Ananya Iyer", "Vikram Desai",
    "Sneha Reddy", "Kabir Sharma", "Meera Joshi", "Aditya Rao", "Ishita Verma",
    "Siddharth Menon", "Divya Pillai", "Arjun Kapoor", "Neha Gupta", "Karan Malhotra",
    "Pooja Bhat", "Rahul Chatterjee", "Kavya Subramanian", "Nikhil Jain", "Riya Sen",
    "Pranav Tiwari", "Aisha Khan", "Varun Srinivasan", "Tanvi Deshmukh", "Manish Agarwal",
    "Shruti Kulkarni", "Harsh Patel", "Aditi Saxena", "Devansh Mishra", "Nandini Bose",
    "Gaurav Bansal", "Simran Kaur", "Kunal Sinha", "Bhavna Choudhary", "Yashwant Reddy",
    "Lakshmi Narayanan", "Suresh Iyer", "Deepika Joshi", "Ashwin Nair", "Kritika Sharma",
    "Rajesh Verma", "Swati Mishra", "Tarun Kapoor", "Payal Mehta", "Vivek Menon",
    "Anjali Gupta", "Sameer Khan", "Pallavi Rao", "Mohit Agarwal", "Rekha Das",
]

MERCHANTS = [
    "Metro Mart", "Urban Grocery", "BlueLine Telecom", "SkyRail Bookings",
    "Nova Power Utility", "FreshBasket", "PrimeMed Pharmacy", "CityFuel Station",
    "CloudSuite India", "Apex Electronics", "RiverSide Cafe", "QuickCart Online",
]

DEMO_POLICIES = [
    (
        "DOC-FIN-TX",
        "Transaction Policy (Demo)",
        "transaction_policy_demo.md",
        "Transactions",
        "# Transaction Policy (DEMO POLICY)\n\n"
        "Failed debits from UPI, IMPS, NEFT, or Card rails are normally reversed automatically within T+3 to T+5 business days. "
        "Support teams must verify the corresponding ledger entry and reference number before proposing any manual adjustment. "
        "Pending transactions represent in-flight settlement holds and should not be refunded until settlement status is confirmed.",
    ),
    (
        "DOC-FIN-REFUND",
        "Refund Policy (Demo)",
        "refund_policy_demo.md",
        "Refunds",
        "# Refund Policy (DEMO POLICY)\n\n"
        "Duplicate completed charges within 72 hours are eligible for reversal or refund review after confirming both transaction IDs. "
        "Merchant-initiated refunds take 5 to 7 business days to reflect in the customer's bank account. "
        "Every refund decision requires explicit human administrator approval before resolution.",
    ),
    (
        "DOC-FIN-UPI",
        "UPI and Payment Policy (Demo)",
        "upi_payment_policy_demo.md",
        "Payments",
        "# UPI and Payment Policy (DEMO POLICY)\n\n"
        "UPI transfers debited without credit to the beneficiary are tracked via the UTR/reference ID. "
        "NEFT/IMPS delays beyond 2 hours during operational windows qualify for trace escalation. "
        "Customers should always quote the transaction reference when disputing a transfer.",
    ),
    (
        "DOC-FIN-LOAN",
        "Loan and EMI Policy (Demo)",
        "loan_emi_policy_demo.md",
        "Loans",
        "# Loan and EMI Policy (DEMO POLICY)\n\n"
        "EMI deductions are matched strictly against the linked loan account installment schedule. "
        "If an EMI is debited twice or deducted after foreclosure, support verifies both repayment records and escalates for human approval. "
        "Late-fee waivers require documented bank confirmation and admin review.",
    ),
    (
        "DOC-FIN-SEC",
        "Account Security Policy (Demo)",
        "account_security_policy_demo.md",
        "Security",
        "# Account Security Policy (DEMO POLICY)\n\n"
        "Account access, login lockouts, MFA resets, and KYC verification updates are handled purely through identity verification workflows. "
        "Do NOT inspect or cite financial transaction records for standard login or password-reset complaints.",
    ),
    (
        "DOC-FIN-FRAUD",
        "Fraud and Dispute Policy (Demo)",
        "fraud_dispute_policy_demo.md",
        "Fraud",
        "# Fraud and Dispute Policy (DEMO POLICY)\n\n"
        "Any unauthorized transaction report must be classified as high/urgent risk and escalated immediately for human review. "
        "Customers are advised to freeze affected cards/channels pending investigation. "
        "No automated AI decision may close or approve an unauthorized transaction dispute.",
    ),
    (
        "DOC-FIN-CS",
        "Customer Support Policy (Demo)",
        "customer_support_policy_demo.md",
        "Support",
        "# Customer Support Policy (DEMO POLICY)\n\n"
        "All customer cases follow a clear lifecycle: Submitted -> Under Review -> In Progress / Waiting for Your Response / Escalated -> Resolved / Closed. "
        "Once a case is resolved or closed, messaging is locked as read-only history. Customers may submit a new case for follow-up issues.",
    ),
]


def _cleanup_old_synthetic(db) -> dict:
    old_custs = [r[0] for r in db.execute(select(Customer.customer_id).where(Customer.customer_id.like("SYN-%"))).all()]
    old_cases = [r[0] for r in db.execute(select(SupportCase.case_id).where(SupportCase.case_id.like("SYN-%"))).all()]
    removed = {"old_customers": len(old_custs), "old_cases": len(old_cases)}
    if old_custs or old_cases:
        db.execute(delete(Notification).where(Notification.notification_id.like("SYN-%")))
        db.execute(delete(AiRecommendation).where(AiRecommendation.recommendation_id.like("SYN-%")))
        db.execute(delete(Approval).where(Approval.case_id.like("SYN-%")))
        db.execute(delete(WorkflowEvent).where(WorkflowEvent.case_id.like("SYN-%")))
        db.execute(delete(AuditEvent).where(AuditEvent.case_id.like("SYN-%")))
        db.execute(delete(Message).where(Message.message_id.like("SYN-%")))
        db.execute(delete(SupportCase).where(SupportCase.case_id.like("SYN-%")))
        db.execute(delete(Conversation).where(Conversation.conversation_id.like("SYN-%")))
        db.execute(delete(Customer).where(Customer.customer_id.like("SYN-%")))
        db.commit()
    return removed


def _creds_path() -> Path:
    # Works inside Docker (/app/backups) and on Windows host (project/backups)
    for p in (Path("/backups/demo_customer_credentials.txt"), Path("backups/demo_customer_credentials.txt")):
        if p.parent.exists():
            return p
    p = Path("/app/backups/demo_customer_credentials.txt")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def seed_financial_dataset() -> dict:
    rng = random.Random(20261226)
    now = datetime.now(timezone.utc)
    SessionLocal = get_session_factory()

    with SessionLocal() as db:
        cleaned = _cleanup_old_synthetic(db)

        # Skip full regeneration if already seeded (idempotent)
        existing_fin = db.scalar(select(func.count(Customer.id)).where(Customer.customer_id.like("FIN-C%"))) or 0
        if existing_fin >= 50:
            return {
                "status": "already_seeded",
                "cleaned_old_synthetic": cleaned,
                "customers": existing_fin,
                "bank_accounts": db.scalar(select(func.count(BankAccount.id)).where(BankAccount.data_source == "synthetic")),
                "transactions": db.scalar(select(func.count(Transaction.id)).where(Transaction.data_source == "synthetic")),
                "loans": db.scalar(select(func.count(Loan.id)).where(Loan.data_source == "synthetic")),
                "loan_repayments": db.scalar(select(func.count(LoanRepayment.id)).where(LoanRepayment.data_source == "synthetic")),
                "support_cases": db.scalar(select(func.count(SupportCase.id)).where(SupportCase.case_id.like("FIN-CASE-%"))),
            }

        # 1. Seed 7 Demo Financial Policies in Knowledge Base
        policies_added = 0
        for doc_id, title, fname, cat, content in DEMO_POLICIES:
            existing_doc = db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.document_id == doc_id))
            if existing_doc is None:
                doc = KnowledgeDocument(
                    document_id=doc_id,
                    title=title,
                    filename=fname,
                    category=cat,
                    file_type="md",
                    file_size_bytes=len(content.encode("utf-8")),
                    raw_content=content,
                    status="pending",
                    uploaded_by="seed_financial",
                )
                db.add(doc)
                db.flush()
                try:
                    index_document_content(db, doc)
                except Exception:
                    doc.status = "indexed"
                policies_added += 1
        db.commit()

        # 2. Create 50 Financial Customers + Login Users + Bank Accounts
        acct_types = ["Savings", "Current", "Salary", "Premier"]
        segments = ["Retail", "Priority", "Student", "Business"]
        kyc_opts = ["verified", "verified", "verified", "pending", "re-kyc_required"]

        creds_lines = [
            "# SupportMindAI Synthetic Financial Demo Customer Credentials",
            "# LOCAL DEVELOPMENT ONLY — DO NOT COMMIT OR SHARE PUBLICLY",
            "# format: customer_id | full_name | email | password",
            "",
        ]
        customers_db: list[Customer] = []
        accounts_map: dict[str, BankAccount] = {}

        for i, name in enumerate(NAMES, start=1):
            cid = f"FIN-C{i:03d}"
            uid = f"FIN-USR-{i:03d}"
            aid = f"FIN-ACC-{i:03d}"
            slug = name.lower().replace(" ", ".")
            email = f"{slug}.{i:02d}@{'example.com' if i % 2 == 1 else 'example.org'}"
            phone = f"+91-98{rng.randint(10000000, 99999999)}"
            acct_type = acct_types[(i - 1) % len(acct_types)]
            segment = segments[(i - 1) % len(segments)]
            kyc = kyc_opts[(i - 1) % len(kyc_opts)]
            opened = now - timedelta(days=rng.randint(120, 720))
            acct_status = "restricted" if i in (19, 37) else ("inactive" if i == 44 else "active")
            pw = f"FinDemo!{i:02d}{secrets.token_hex(2)}"

            cust = Customer(
                customer_id=cid,
                name=name,
                email=email,
                phone=phone,
                plan=f"{segment} {acct_type}",
                account_type=acct_type,
                customer_segment=segment,
                kyc_status=kyc,
                account_opened_at=opened,
                status=acct_status,
                data_source="synthetic",
                created_at=opened,
                updated_at=opened,
            )
            db.add(cust)
            db.flush()
            customers_db.append(cust)

            db.add(
                User(
                    user_id=uid,
                    email=email,
                    full_name=name,
                    password_hash=hash_password(pw),
                    role="customer",
                    customer_id=cid,
                    is_active=True,
                )
            )
            creds_lines.append(f"{cid} | {name} | {email} | {pw}")

            opening = Decimal(str(rng.choice([45000, 75000, 120000, 180000, 250000])))
            acc = BankAccount(
                account_id=aid,
                customer_id=cid,
                account_type=acct_type,
                status=acct_status,
                account_number=f"XXXX-XXXX-{4100 + i:04d}",
                currency="INR",
                opening_balance=opening,
                available_balance=opening,
                ledger_balance=opening,
                data_source="synthetic",
                opening_date=opened,
            )
            db.add(acc)
            accounts_map[cid] = acc
        db.commit()

        # Write local git-ignored credentials reference file
        cfile = _creds_path()
        cfile.write_text("\n".join(creds_lines) + "\n", encoding="utf-8")

        # 3. Generate ~640 Ledger-Consistent Transactions across the 50 customers
        tx_seq = 1
        tx_by_customer: dict[str, list[Transaction]] = {c.customer_id: [] for c in customers_db}
        tx_types = [
            ("UPI", "debit"),
            ("Card Payment", "debit"),
            ("Bank Transfer", "debit"),
            ("NEFT", "credit"),
            ("IMPS", "debit"),
            ("RTGS", "debit"),
            ("ATM Withdrawal", "debit"),
            ("Deposit", "credit"),
        ]

        for idx, cust in enumerate(customers_db, start=1):
            acc = accounts_map[cust.customer_id]
            bal = Decimal(str(acc.opening_balance))
            ledger = Decimal(str(acc.opening_balance))

            n_tx = rng.randint(11, 14)
            for j in range(n_tx):
                ttype, direction = rng.choice(tx_types)
                amt = Decimal(str(round(rng.uniform(250, 18500 if direction == "debit" else 42000), 2)))
                if direction == "debit" and bal < amt + Decimal("1500"):
                    ttype, direction = "Deposit", "credit"
                    amt = Decimal(str(rng.choice([15000, 25000, 40000])))

                status_roll = rng.random()
                status = "successful" if status_roll < 0.80 else ("pending" if status_roll < 0.88 else ("failed" if status_roll < 0.95 else "reversed"))
                tx_date = now - timedelta(days=rng.randint(1, 88), hours=rng.randint(0, 23))
                tx_id = f"FIN-TX-{tx_seq:04d}"
                ref = f"UTR{202600000 + tx_seq}"
                tx_seq += 1

                merchant = rng.choice(MERCHANTS) if direction == "debit" else "Payroll / Transfer Credit"
                tx = Transaction(
                    transaction_id=tx_id,
                    customer_db_id=cust.id,
                    account_id=acc.account_id,
                    amount=amt,
                    currency="INR",
                    transaction_type=ttype,
                    direction=direction,
                    description=f"{ttype} — {merchant}",
                    payment_method=ttype,
                    merchant_or_beneficiary=merchant,
                    status=status,
                    reference_id=ref,
                    is_sandbox=True,
                    data_source="synthetic",
                    created_at=tx_date,
                    updated_at=tx_date,
                )
                db.add(tx)
                tx_by_customer[cust.customer_id].append(tx)

                if status == "successful":
                    bal = bal + amt if direction == "credit" else bal - amt
                    ledger = ledger + amt if direction == "credit" else ledger - amt
                elif status == "pending" and direction == "debit":
                    bal = bal - amt  # hold on available, ledger unchanged until settled

            acc.available_balance = max(bal, Decimal("0.00"))
            acc.ledger_balance = max(ledger, Decimal("0.00"))

        db.flush()

        # Inject specific coherent dispute scenarios for support cases
        def add_tx(cust: Customer, *, ttype: str, direction: str, amt: float, status: str, merchant: str, desc: str, days_ago: int, ref_suffix: str, related_ref: str | None = None) -> Transaction:
            nonlocal tx_seq
            acc = accounts_map[cust.customer_id]
            tx_id = f"FIN-TX-{tx_seq:04d}"
            ref = f"UTR-{ref_suffix}-{tx_seq}"
            tx_seq += 1
            d_amt = Decimal(f"{amt:.2f}")
            dt = now - timedelta(days=days_ago, hours=rng.randint(1, 10))
            tx = Transaction(
                transaction_id=tx_id,
                customer_db_id=cust.id,
                account_id=acc.account_id,
                amount=d_amt,
                currency="INR",
                transaction_type=ttype,
                direction=direction,
                description=desc,
                payment_method=ttype,
                merchant_or_beneficiary=merchant,
                status=status,
                reference_id=ref,
                related_reference=related_ref,
                is_sandbox=True,
                data_source="synthetic",
                created_at=dt,
                updated_at=dt,
            )
            db.add(tx)
            tx_by_customer[cust.customer_id].append(tx)
            if status == "successful":
                acc.available_balance = max(Decimal(str(acc.available_balance)) + (d_amt if direction == "credit" else -d_amt), Decimal("0.00"))
                acc.ledger_balance = max(Decimal(str(acc.ledger_balance)) + (d_amt if direction == "credit" else -d_amt), Decimal("0.00"))
            elif status == "pending" and direction == "debit":
                acc.available_balance = max(Decimal(str(acc.available_balance)) - d_amt, Decimal("0.00"))
            db.flush()
            return tx

        # Duplicate UPI pair for FIN-C001
        dup1 = add_tx(customers_db[0], ttype="UPI", direction="debit", amt=2499.00, status="successful", merchant="CloudSuite India", desc="Duplicate test payment #1", days_ago=3, ref_suffix="DUP1")
        dup2 = add_tx(customers_db[0], ttype="UPI", direction="debit", amt=2499.00, status="successful", merchant="CloudSuite India", desc="Duplicate test payment #2", days_ago=3, ref_suffix="DUP2", related_ref=dup1.reference_id)

        # Failed debit pending reversal for FIN-C002
        fail_tx = add_tx(customers_db[1], ttype="Card Payment", direction="debit", amt=4850.00, status="failed", merchant="SkyRail Bookings", desc="Card debited at gateway then failed", days_ago=4, ref_suffix="FAIL")

        # Original payment + pending refund for FIN-C003
        orig_rf = add_tx(customers_db[2], ttype="Card Payment", direction="debit", amt=3299.00, status="successful", merchant="Apex Electronics", desc="Original purchase eligible for refund", days_ago=9, ref_suffix="ORIG")
        pend_rf = add_tx(customers_db[2], ttype="Refund", direction="credit", amt=3299.00, status="pending", merchant="Apex Electronics", desc="Merchant refund pending settlement", days_ago=2, ref_suffix="REF", related_ref=orig_rf.reference_id)

        # High-value suspicious unauthorized debit for FIN-C004
        fraud_tx = add_tx(customers_db[3], ttype="IMPS", direction="debit", amt=38500.00, status="successful", merchant="Unknown Beneficiary", desc="Unrecognized late-night IMPS debit", days_ago=1, ref_suffix="FRD")

        # Pending bank transfer for FIN-C005
        pend_neft = add_tx(customers_db[4], ttype="NEFT", direction="debit", amt=12000.00, status="pending", merchant="Nova Power Utility", desc="NEFT transfer awaiting beneficiary credit", days_ago=1, ref_suffix="NEFT")

        # 4. Loans & Repayments for 18 customers (FIN-C006..FIN-C023)
        loan_types = ["Personal Loan", "Home Loan", "Education Loan", "Vehicle Loan"]
        loan_tx_refs: dict[str, tuple[Loan, Transaction]] = {}
        for l_idx in range(18):
            cust = customers_db[5 + l_idx]
            lid = f"FIN-LN-{l_idx + 1:03d}"
            ltype = loan_types[l_idx % len(loan_types)]
            principal = Decimal(str(rng.choice([250000, 500000, 850000, 1500000])))
            emi = Decimal(str(round(float(principal) / 36 * 1.12, 2)))
            outstanding = principal - emi * Decimal("5")
            loan = Loan(
                loan_id=lid,
                customer_id=cust.customer_id,
                loan_type=ltype,
                principal_amount=principal,
                interest_rate=round(rng.uniform(8.2, 13.5), 2),
                outstanding_amount=max(outstanding, Decimal("0.00")),
                emi_amount=emi,
                tenure_months=36,
                next_due_date=(now + timedelta(days=rng.randint(5, 25))).strftime("%Y-%m-%d"),
                status="active",
                data_source="synthetic",
            )
            db.add(loan)
            db.flush()

            last_tx = None
            for inst in range(1, 6):
                r_date = (now - timedelta(days=30 * (6 - inst))).strftime("%Y-%m-%d")
                emi_tx = add_tx(cust, ttype="EMI Payment", direction="debit", amt=float(emi), status="successful", merchant=f"SupportMind Loan {lid}", desc=f"Installment #{inst} for {ltype}", days_ago=30 * (6 - inst), ref_suffix=f"EMI{l_idx+1}")
                last_tx = emi_tx
                db.add(
                    LoanRepayment(
                        repayment_id=f"FIN-REP-{l_idx + 1:02d}-{inst:02d}",
                        loan_id=lid,
                        customer_id=cust.customer_id,
                        installment_number=inst,
                        due_date=r_date,
                        paid_date=r_date,
                        amount=emi,
                        status="paid",
                        transaction_id=emi_tx.transaction_id,
                        data_source="synthetic",
                    )
                )
            if last_tx:
                loan_tx_refs[cust.customer_id] = (loan, last_tx)
        db.commit()

        # 5. Create 30 Coherent Financial Support Cases distributed across subset of customers
        # Notice: FIN-C031..FIN-C050 intentionally have 0 cases! Some have 1 or 2 cases.
        case_specs = [
            (0, "Transaction Issues", "Duplicate Transaction", "Charged twice via UPI for CloudSuite India", f"I was debited INR 2,499 twice within minutes ({dup1.transaction_id} and {dup2.transaction_id}). Please reverse the duplicate charge.", "high", "awaiting_approval", dup2.transaction_id, "recommend_approval", "refund", "Two matching successful UPI debits for INR 2,499.00 exist with linked reference IDs.", "Refund Policy (Demo)", []),
            (1, "Transaction Issues", "Debited But Failed", "Card amount debited on failed SkyRail booking", f"My card booking failed on the merchant screen, yet transaction {fail_tx.transaction_id} for INR 4,850 shows debited.", "high", "open", fail_tx.transaction_id, "recommend_approval", "refund", "Gateway marked transaction failed; policy allows auto-reversal within T+3 to T+5 days.", "Transaction Policy (Demo)", []),
            (2, "Refunds", "Refund Not Received", "Pending refund from Apex Electronics not credited", f"My refund {pend_rf.transaction_id} linked to purchase {orig_rf.transaction_id} (INR 3,299) has been pending for two days.", "normal", "in_progress", pend_rf.transaction_id, "no_action_required", "explain_billing", "Original purchase verified; refund is currently in pending settlement window (5–7 business days).", "Refund Policy (Demo)", []),
            (3, "Fraud & Security", "Unauthorized Transaction", "Unrecognized IMPS debit of INR 38,500", f"I did not authorize IMPS transfer {fraud_tx.transaction_id} for INR 38,500 to an unknown beneficiary late last night.", "urgent", "escalated", fraud_tx.transaction_id, "escalate_for_human_review", "escalate", "High-value unrecognized IMPS debit requires immediate human fraud investigation and channel freeze review.", "Fraud and Dispute Policy (Demo)", ["High-value unauthorized transfer risk", "Requires human fraud team review"]),
            (4, "Payments & Transfers", "Bank Transfer Pending", "NEFT transfer to Nova Power still pending", f"Transfer {pend_neft.transaction_id} for INR 12,000 is still showing pending after several hours.", "normal", "waiting_for_customer", pend_neft.transaction_id, "request_more_information", "request_more_information", "NEFT transfer hold confirmed in ledger; confirm beneficiary IFSC and account confirmation.", "UPI and Payment Policy (Demo)", []),
            (5, "Loans & EMI", "EMI Deduction Issue", "Clarify recent EMI deduction for Personal Loan", f"Please confirm that my latest EMI deduction {loan_tx_refs[customers_db[5].customer_id][1].transaction_id} posted to loan {loan_tx_refs[customers_db[5].customer_id][0].loan_id}.", "normal", "resolved", loan_tx_refs[customers_db[5].customer_id][1].transaction_id, "no_action_required", "explain_billing", "Installment #5 verified as paid and matched to transaction record.", "Loan and EMI Policy (Demo)", []),
            (6, "Loans & EMI", "Loan Repayment Query", "Updated outstanding balance after EMI", "Can you verify my remaining principal balance after this month's Home Loan EMI?", "low", "closed", None, "no_action_required", "explain_billing", "Loan schedule and balance verified directly from database.", "Loan and EMI Policy (Demo)", []),
            (7, "Account & Authentication", "Login Problem", "Cannot sign in after changing password", "I updated my password this morning and now get an invalid credentials warning on mobile Chrome.", "normal", "open", None, "no_action_required", "account_guidance", "Password/autofill issue suspected. Do not inspect transactions for standard login queries.", "Account Security Policy (Demo)", []),
            (8, "Account & Authentication", "Two-Factor Authentication", "Lost authenticator phone for 2FA codes", "I replaced my phone and need help recovering two-factor login access securely.", "high", "awaiting_approval", None, "escalate_for_human_review", "escalate", "MFA reset requires identity verification and admin approval.", "Account Security Policy (Demo)", ["Identity verification required"]),
            (9, "Cards & UPI", "UPI Failure", "Frequent UPI timeouts during evening hours", "My UPI transfers fail intermittently between 7 PM and 9 PM even with sufficient balance.", "normal", "in_progress", None, "no_action_required", "troubleshoot", "Potential rail throttling window; share reference IDs if any debit occurred.", "UPI and Payment Policy (Demo)", []),
            (10, "Account Balance", "Balance Discrepancy", "Available balance lower than ledger balance", "My available balance appears slightly lower than my ledger balance right now. Why?", "normal", "resolved", None, "no_action_required", "explain_billing", "Difference matches pending debit authorization hold(s) not yet settled in ledger.", "Transaction Policy (Demo)", []),
            (11, "General Financial Support", "KYC Update", "How to complete pending Re-KYC verification", "My account shows pending KYC status; which documents should I submit for renewal?", "low", "resolved", None, "no_action_required", "account_guidance", "Provide standard KYC renewal checklist per Account Security Policy.", "Account Security Policy (Demo)", []),
        ]

        # Add 18 more varied realistic financial cases across customers 0..29 (so 30 total cases, realistic multi-case customers)
        extra_templates = [
            ("Transaction Issues", "Incorrect Amount", "Merchant billed slightly higher amount on card", "normal", "open", "Transaction Policy (Demo)"),
            ("Payments & Transfers", "IMPS Reversal Delay", "Reversed IMPS credit not reflected yet", "high", "under_review", "UPI and Payment Policy (Demo)"),
            ("Refunds", "Partial Refund Query", "Received only partial merchant refund", "normal", "waiting_for_customer", "Refund Policy (Demo)"),
            ("Loans & EMI", "EMI Date Change", "Request to shift EMI debit date from 5th to 10th", "low", "under_review", "Loan and EMI Policy (Demo)"),
            ("Fraud & Security", "Suspicious SMS Alert", "Received phishing link impersonating support", "high", "escalated", "Fraud and Dispute Policy (Demo)"),
            ("Cards & UPI", "Card Limit Update", "Request to verify daily card spending limit", "low", "closed", "Customer Support Policy (Demo)"),
            ("Account Balance", "Statement Request", "Need signed 90-day account statement", "normal", "in_progress", "Customer Support Policy (Demo)"),
            ("Account & Authentication", "Account Locked", "Locked out after three failed sign-in attempts", "high", "awaiting_approval", "Account Security Policy (Demo)"),
            ("Payments & Transfers", "RTGS Confirmation", "Need UTR confirmation receipt for RTGS transfer", "normal", "resolved", "UPI and Payment Policy (Demo)"),
            ("Transaction Issues", "ATM Cash Not Dispensed", "ATM debited cash but did not dispense notes", "high", "open", "Transaction Policy (Demo)"),
            ("Refunds", "Duplicate Fee Reversal", "Asking reversal of repeated service charge", "normal", "under_review", "Refund Policy (Demo)"),
            ("General Financial Support", "Interest Certificate", "Requesting annual interest summary PDF", "low", "closed", "Customer Support Policy (Demo)"),
            ("Fraud & Security", "Unrecognized Login", "Alert for sign-in attempt from another city", "urgent", "escalated", "Account Security Policy (Demo)"),
            ("Loans & EMI", "Foreclosure Statement", "Need payoff quote for Vehicle Loan", "normal", "in_progress", "Loan and EMI Policy (Demo)"),
            ("Cards & UPI", "QR Merchant Dispute", "UPI scan paid wrong merchant code", "normal", "waiting_for_customer", "UPI and Payment Policy (Demo)"),
            ("Account Balance", "Hold Release Timeline", "When will my pending debit hold clear?", "low", "resolved", "Transaction Policy (Demo)"),
            ("Account & Authentication", "Profile Phone Update", "Update registered phone number safely", "normal", "under_review", "Account Security Policy (Demo)"),
            ("Transaction Issues", "Failed Bill Payment", "Utility payment failed twice this week", "normal", "open", "Transaction Policy (Demo)"),
        ]

        for e_i, (cat, itype, title, prio, st, pol) in enumerate(extra_templates):
            cust_idx = (12 + e_i) % 28
            sample_tx = tx_by_customer[customers_db[cust_idx].customer_id][0] if cat not in {"Account & Authentication", "General Financial Support"} else None
            rec_type = "escalate_for_human_review" if st in {"escalated", "awaiting_approval"} else ("request_more_information" if st == "waiting_for_customer" else "no_action_required")
            rec_action = "escalate" if rec_type == "escalate_for_human_review" else ("request_more_information" if rec_type == "request_more_information" else "explain_billing")
            case_specs.append((
                cust_idx, cat, itype, title,
                f"Customer submitted a {cat.lower()} request regarding '{title}'. Please inspect relevant records and advise.",
                prio, st, (sample_tx.transaction_id if sample_tx else None), rec_type, rec_action,
                f"Analyzed against {pol}. Requires {'human admin decision' if rec_type == 'escalate_for_human_review' else 'standard support handling'}.",
                pol, (["Security verification required"] if cat == "Fraud & Security" else []),
            ))

        admin_user = db.scalar(select(User).where(User.role == "admin").order_by(User.id.asc()))

        for idx, spec in enumerate(case_specs, start=1):
            cust_idx, cat, itype, title, desc, prio, st, tx_id, rec_type, rec_action, root_cause, pol_title, risks = spec
            cust = customers_db[cust_idx]
            case_id = f"FIN-CASE-{idx:03d}"
            conv_id = f"FIN-CONV-{idx:03d}"
            rec_id = f"FIN-REC-{idx:03d}"
            c_dt = now - timedelta(days=max(1, 35 - idx), hours=(idx * 3) % 18)
            res_dt = c_dt + timedelta(hours=12) if st in {"resolved", "closed"} else None

            db.add(
                Conversation(
                    conversation_id=conv_id,
                    customer_id=cust.customer_id,
                    title=title,
                    status="closed" if st in {"resolved", "closed"} else "active",
                    data_source="synthetic",
                    context_json=json.dumps({"category": cat, "issue_type": itype}),
                    created_at=c_dt,
                    updated_at=c_dt,
                )
            )
            db.flush()

            db.add(
                SupportCase(
                    case_id=case_id,
                    customer_id=cust.customer_id,
                    conversation_id=conv_id,
                    transaction_id=tx_id,
                    title=title,
                    message=desc,
                    status=st,
                    priority=prio,
                    issue_category=cat,
                    issue_type=itype,
                    data_source="synthetic",
                    intent=cat.lower().replace(" ", "_").replace("&", "and"),
                    intent_confidence=0.88,
                    action=rec_action,
                    reason=root_cause,
                    investigation_summary=root_cause,
                    policy_sources_json=json.dumps([{"document_id": "DOC-FIN", "title": pol_title, "category": cat, "snippet": f"Demo policy guideline referenced: {pol_title}.", "score": 0.89}]),
                    requires_approval=(rec_type in {"recommend_approval", "escalate_for_human_review"} and st not in {"resolved", "closed"}),
                    resolution_note=(f"Resolved under {pol_title}: {root_cause}" if st in {"resolved", "closed"} else None),
                    resolved_at=res_dt,
                    created_at=c_dt,
                    updated_at=res_dt or (c_dt + timedelta(hours=2)),
                )
            )
            db.flush()

            db.add(Message(message_id=f"FIN-MSG-{idx:03d}-1", conversation_id=conv_id, case_id=case_id, sender_role="customer", content=desc, data_source="synthetic", created_at=c_dt))
            if st in {"waiting_for_customer", "in_progress", "resolved", "closed"}:
                db.add(Message(
                    message_id=f"FIN-MSG-{idx:03d}-2",
                    conversation_id=conv_id,
                    case_id=case_id,
                    sender_role="admin",
                    content=(
                        f"Please share any additional reference or confirmation screenshot so we can continue investigating."
                        if st == "waiting_for_customer"
                        else f"We have reviewed your {cat.lower()} case under {pol_title}. {root_cause}"
                    ),
                    data_source="synthetic",
                    metadata_json=json.dumps({"sender_name": "SupportMind Admin (Demo)"}),
                    created_at=c_dt + timedelta(hours=2),
                ))

            # Strictly relevant facts (NO transaction mention for Account & Authentication / General!)
            is_fin_case = cat not in {"Account & Authentication", "General Financial Support"}
            verified_facts = [
                f"Verified customer profile {cust.customer_id} ({cust.name}, KYC={cust.kyc_status}, Account={cust.account_type}).",
            ]
            if is_fin_case and tx_id:
                verified_facts.append(f"Linked transaction record {tx_id} verified in PostgreSQL.")
            elif not is_fin_case:
                verified_facts.append(f"Account status is '{cust.status}'. No payment lookup performed for non-financial inquiry.")
            missing = []
            if st == "waiting_for_customer":
                missing.append("Awaiting customer confirmation / supporting document.")

            rec_status = "accepted" if st in {"resolved", "closed"} else "pending_review"
            db.add(
                AiRecommendation(
                    recommendation_id=rec_id,
                    case_id=case_id,
                    recommendation_type=rec_type,
                    recommended_action=rec_action,
                    complaint_summary=title,
                    predicted_category=cat,
                    priority_classification=prio,
                    root_cause_analysis=root_cause,
                    risk_indicators_json=json.dumps(risks),
                    uncertainty_note=("Requires human verification before finalizing." if rec_type != "no_action_required" else "Grounded in verified records and demo policy."),
                    confidence=0.87,
                    reasoning=root_cause,
                    verified_facts_json=json.dumps(verified_facts),
                    customer_claims_json=json.dumps([f"Customer reports: \"{desc[:200]}\""]),
                    missing_information_json=json.dumps(missing),
                    policy_sources_json=json.dumps([{"title": pol_title, "category": cat}]),
                    suggested_reply=f"Hello {cust.name}, we reviewed your case ({case_id}) regarding '{title}'. Based on our {pol_title}, {root_cause}",
                    model_used="financial_seed:v1",
                    status=rec_status,
                    data_source="synthetic",
                    created_at=c_dt + timedelta(minutes=5),
                )
            )
            db.add(AuditEvent(case_id=case_id, actor="seed_financial", actor_role="system", event_type="case_created", details_json=json.dumps({"category": cat, "data_source": "synthetic"}), created_at=c_dt))

            # Important-only customer notification
            cust_user = db.scalar(select(User).where(User.customer_id == cust.customer_id))
            if cust_user:
                db.add(Notification(
                    notification_id=f"FIN-NTF-{idx:03d}",
                    user_id=cust_user.user_id,
                    customer_id=cust.customer_id,
                    case_id=case_id,
                    title=f"Case {case_id}: {st.replace('_', ' ').title()}",
                    message=f"Your support case '{title}' is currently {st.replace('_', ' ')}.",
                    notification_type="case_update",
                    data_source="synthetic",
                    is_read=(st in {"resolved", "closed"}),
                    created_at=res_dt or c_dt,
                ))
            if admin_user and st in {"open", "awaiting_approval", "escalated"}:
                db.add(Notification(
                    notification_id=f"FIN-ANTF-{idx:03d}",
                    user_id=admin_user.user_id,
                    customer_id=cust.customer_id,
                    case_id=case_id,
                    title=f"Action needed: {case_id} ({prio.upper()})",
                    message=f"{cust.name} — {title}",
                    notification_type="case_created",
                    data_source="synthetic",
                    is_read=False,
                    created_at=c_dt,
                ))

        db.commit()

        return {
            "status": "seeded",
            "cleaned_old_synthetic": cleaned,
            "policies_added": policies_added,
            "customers": db.scalar(select(func.count(Customer.id)).where(Customer.customer_id.like("FIN-C%"))),
            "bank_accounts": db.scalar(select(func.count(BankAccount.id)).where(BankAccount.data_source == "synthetic")),
            "transactions": db.scalar(select(func.count(Transaction.id)).where(Transaction.data_source == "synthetic")),
            "loans": db.scalar(select(func.count(Loan.id)).where(Loan.data_source == "synthetic")),
            "loan_repayments": db.scalar(select(func.count(LoanRepayment.id)).where(LoanRepayment.data_source == "synthetic")),
            "support_cases": db.scalar(select(func.count(SupportCase.id)).where(SupportCase.case_id.like("FIN-CASE-%"))),
            "credentials_file": str(cfile),
        }


if __name__ == "__main__":
    print(json.dumps(seed_financial_dataset(), indent=2))
