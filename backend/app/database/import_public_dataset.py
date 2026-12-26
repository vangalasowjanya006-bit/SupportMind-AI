"""Import cleaned customer-support records from verified public open dataset.

Primary Dataset: Bitext Customer Support LLM Chatbot Training Dataset
Publisher: Bitext (via Hugging Face Hub)
Source URL: https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset
License: CDLA-Sharing-1.0 (Community Data License Agreement – Sharing, Version 1.0)

Stores records strictly in `public_complaints` with data_source='public_dataset'.
Never creates registered users or fake customer accounts.
Idempotent: skips existing `source_record_id` values.
"""

from datetime import datetime, timezone
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from sqlalchemy import func, select

from app.database.session import get_session_factory
from app.models import PublicComplaint

DATASET_NAME = "Bitext Customer Support Dataset"
PUBLISHER = "Bitext (via Hugging Face Hub)"
SOURCE_URL = "https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset"
API_URL = "https://datasets-server.huggingface.co/rows"
LICENSE_NAME = "CDLA-Sharing-1.0"


def _clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", (raw or "").strip())[:3000]


def import_public_support_dataset(length: int = 100) -> dict:
    params = urllib.parse.urlencode(
        {
            "dataset": "bitext/Bitext-customer-support-llm-chatbot-training-dataset",
            "config": "default",
            "split": "train",
            "offset": "0",
            "length": str(min(length, 100)),
        }
    )
    url = f"{API_URL}?{params}"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "EnterpriseAgenticSupport/2.0 (Academic Project)",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": str(exc), "inserted": 0}

    rows = payload.get("rows") or []
    now = datetime.now(timezone.utc)
    inserted = 0
    skipped = 0

    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        for item in rows:
            idx = item.get("row_idx")
            row = item.get("row") or {}
            instruction = _clean_text(row.get("instruction") or "")
            category = (row.get("category") or "GENERAL").strip().title()
            intent = (row.get("intent") or "").strip() or None
            response = _clean_text(row.get("response") or "")[:250] or None

            if idx is None or len(instruction) < 10:
                skipped += 1
                continue

            source_record_id = f"BITEXT-{idx}"
            if db.scalar(
                select(PublicComplaint).where(PublicComplaint.source_record_id == source_record_id)
            ):
                skipped += 1
                continue

            db.add(
                PublicComplaint(
                    source_record_id=source_record_id,
                    dataset_name=DATASET_NAME,
                    publisher=PUBLISHER,
                    source_url=SOURCE_URL,
                    license=LICENSE_NAME,
                    product_category=category,
                    sub_issue=intent,
                    complaint_text=instruction,
                    company_response=response,
                    submitted_date=now.strftime("%Y-%m-%d"),
                    data_source="public_dataset",
                    downloaded_at=now,
                )
            )
            inserted += 1

        db.commit()
        total = db.scalar(select(func.count(PublicComplaint.id))) or 0

    return {
        "ok": True,
        "dataset_name": DATASET_NAME,
        "publisher": PUBLISHER,
        "source_url": SOURCE_URL,
        "license": LICENSE_NAME,
        "fetched": len(rows),
        "inserted": inserted,
        "skipped": skipped,
        "total_in_db": total,
    }


if __name__ == "__main__":
    print(json.dumps(import_public_support_dataset(100), indent=2))
