"""Read-only demo helper endpoints for local/development Testing Guide and Demo Accounts.

Strictly disabled when APP_ENV=production.
Reads ONLY:
- Configured DEMO_ADMIN_EMAIL / DEMO_ADMIN_PASSWORD (no other .env variables or secrets)
- backups/demo_customer_credentials.txt (existing synthetic customer credentials)
- docs/TESTING_GUIDE.md (existing testing guide parsed into structured sections)
"""

from pathlib import Path
import re
from typing import Any

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.exceptions import NotFoundError

router = APIRouter(prefix="/api/demo", tags=["Demo"])

SCENARIO_META: dict[str, dict[str, str]] = {
    "FIN-C048": {
        "scenario_id": "TC-01",
        "scenario_name": "Failed UPI Payment",
        "case_ref": "New case (use FIN-TX-0611)",
        "focus": "New case creation, Request More Info, customer reply, Reject & Resolve",
    },
    "FIN-C003": {
        "scenario_id": "TC-02",
        "scenario_name": "Refund Not Received",
        "case_ref": "FIN-CASE-003 (in_progress)",
        "focus": "Pending vs. completed refund check, Approve & Resolve",
    },
    "FIN-C001": {
        "scenario_id": "TC-03",
        "scenario_name": "Duplicate Payment",
        "case_ref": "FIN-CASE-001 (awaiting_approval)",
        "focus": "Duplicate UPI pair review, human approval required",
    },
    "FIN-C006": {
        "scenario_id": "TC-04",
        "scenario_name": "EMI / Loan Repayment Issue",
        "case_ref": "FIN-CASE-006 (resolved)",
        "focus": "Loan/EMI schedule verification, read-only history",
    },
    "FIN-C004": {
        "scenario_id": "TC-05",
        "scenario_name": "Suspicious Transaction / Security",
        "case_ref": "FIN-CASE-004 (escalated, urgent)",
        "focus": "High-risk escalation, verified facts vs. claims",
    },
}


def _ensure_demo_enabled() -> None:
    if get_settings().app_env.lower() == "production":
        raise NotFoundError("Demo endpoints are disabled in production.")


def _find_file(candidates: list[str]) -> Path | None:
    for raw in candidates:
        p = Path(raw)
        if p.exists() and p.is_file():
            return p
    return None


def _parse_demo_credentials() -> list[dict[str, str]]:
    cred_path = _find_file(
        [
            "/app/backups/demo_customer_credentials.txt",
            "/backups/demo_customer_credentials.txt",
            "backups/demo_customer_credentials.txt",
        ]
    )
    if not cred_path:
        return []
    rows: list[dict[str, str]] = []
    for line in cred_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 4:
            rows.append(
                {
                    "customer_id": parts[0],
                    "full_name": parts[1],
                    "email": parts[2],
                    "password": parts[3],
                }
            )
    return rows


@router.get("/accounts")
def get_demo_accounts() -> dict[str, Any]:
    _ensure_demo_enabled()
    settings = get_settings()
    all_rows = _parse_demo_credentials()
    by_id = {r["customer_id"]: r for r in all_rows}

    scenario_customers: list[dict[str, Any]] = []
    featured_ids = list(SCENARIO_META.keys())
    for cid in featured_ids:
        row = by_id.get(cid)
        if row:
            scenario_customers.append(
                {
                    **row,
                    **SCENARIO_META[cid],
                }
            )

    other_customers = [
        {
            "customer_id": r["customer_id"],
            "full_name": r["full_name"],
            "email": r["email"],
            "password": r["password"],
        }
        for r in all_rows
        if r["customer_id"] not in SCENARIO_META
    ]

    return {
        "available": bool(settings.demo_admin_password or all_rows),
        "admin": {
            "role": "admin",
            "label": "Admin Demo Account",
            "email": settings.demo_admin_email,
            "password": settings.demo_admin_password or None,
        },
        "scenario_customers": scenario_customers,
        "other_customers": other_customers,
        "total_demo_customers": len(all_rows),
    }


def _parse_testing_guide_md(text: str) -> dict[str, Any]:
    """Parse docs/TESTING_GUIDE.md into structured scenario objects for clean UI rendering."""
    sections = re.split(r"(?=^## )", text, flags=re.MULTILINE)
    overview_md = ""
    status_mapping: list[dict[str, str]] = []
    scenarios: list[dict[str, Any]] = []

    def _extract_table_rows(md: str) -> list[list[str]]:
        rows: list[list[str]] = []
        for line in md.splitlines():
            s = line.strip()
            if s.startswith("|") and s.endswith("|"):
                cells = [c.strip() for c in s.strip("|").split("|")]
                if all(re.fullmatch(r":?-+:?", c) for c in cells):
                    continue
                rows.append(cells)
        return rows

    for sec in sections:
        header_match = re.match(r"^##\s+(.+)$", sec.strip().splitlines()[0]) if sec.strip() else None
        if not header_match:
            continue
        title = header_match.group(1).strip()

        if title.startswith("1. Platform Overview"):
            overview_md = re.sub(r"^## .+\n?", "", sec, count=1).strip()
        elif title.startswith("3. Case Status Mapping"):
            table = _extract_table_rows(sec)
            if len(table) > 1:
                for row in table[1:]:
                    if len(row) >= 3:
                        status_mapping.append(
                            {
                                "internal": row[0].strip("` "),
                                "customer": row[1].strip("* "),
                                "messaging": row[2],
                            }
                        )
        elif title.startswith("Test Case "):
            # Split into ### subsections (1..14)
            subs = re.split(r"(?=^### )", sec, flags=re.MULTILINE)
            sub_map: dict[str, str] = {}
            for sub in subs[1:]:
                sm = re.match(r"^###\s+(.+)$", sub.strip().splitlines()[0])
                if not sm:
                    continue
                stitle = sm.group(1).strip()
                sbody = re.sub(r"^### .+\n?", "", sub, count=1).strip()
                sub_map[stitle] = sbody

            def _pick(prefix: str) -> str:
                for k, v in sub_map.items():
                    if k.lower().startswith(prefix.lower()):
                        return v
                return ""

            # Derive short id/name from heading: "Test Case 1 — Failed UPI Payment"
            m = re.match(r"Test Case\s+(\d+)\s+[—-]\s+(.+)", title)
            sc_num = m.group(1) if m else str(len(scenarios) + 1)
            sc_name = m.group(2).strip() if m else title

            scenarios.append(
                {
                    "id": f"TC-0{sc_num}",
                    "title": sc_name,
                    "heading": title,
                    "overview": _pick("2. Objective"),
                    "customer_info": _pick("3. Existing Synthetic Customer"),
                    "evidence": _pick("4. Existing Financial Evidence"),
                    "preconditions": _pick("5. Preconditions"),
                    "customer_login": _pick("6. Customer Login"),
                    "customer_actions": _pick("7. Customer Actions"),
                    "admin_login": _pick("8. Admin Login"),
                    "admin_actions": _pick("9. Admin Actions"),
                    "ai_expected": _pick("10. AI Expected Behaviour"),
                    "customer_followup": _pick("11. Customer Follow-up"),
                    "expected_status": _pick("12. Expected Final Status"),
                    "audit_notifications": _pick("13. Expected Audit and Notification Records"),
                    "checklist": _pick("14. Pass/Fail Checklist"),
                }
            )

    return {
        "available": True,
        "overview": overview_md,
        "status_mapping": status_mapping,
        "scenarios": scenarios,
    }


@router.get("/testing-guide")
def get_demo_testing_guide() -> dict[str, Any]:
    demo_accounts_enabled = get_settings().app_env.lower() != "production"
    guide_path = _find_file(
        [
            "/app/docs/TESTING_GUIDE.md",
            "/docs/TESTING_GUIDE.md",
            "docs/TESTING_GUIDE.md",
        ]
    )
    if not guide_path:
        return {
            "available": False,
            "demo_accounts_enabled": demo_accounts_enabled,
            "overview": "",
            "status_mapping": [],
            "scenarios": [],
        }
    parsed = _parse_testing_guide_md(guide_path.read_text(encoding="utf-8"))
    parsed["demo_accounts_enabled"] = demo_accounts_enabled
    return parsed
