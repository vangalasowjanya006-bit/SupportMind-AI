from typing import Any

from pydantic import BaseModel


class ExplorerTableSummary(BaseModel):
    table_name: str
    label: str
    description: str
    row_count: int
    is_empty: bool
    has_status: bool = False


class ExplorerTablePage(BaseModel):
    table_name: str
    label: str
    columns: list[str]
    rows: list[dict[str, Any]]
    total_count: int
    page: int
    page_size: int
    total_pages: int
    available_statuses: list[str] = []


class ExplorerRecordDetail(BaseModel):
    table_name: str
    record_id: str
    record: dict[str, Any]
    relationships: dict[str, Any] = {}
