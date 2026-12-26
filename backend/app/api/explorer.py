from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.explorer import (
    ExplorerRecordDetail,
    ExplorerTablePage,
    ExplorerTableSummary,
)
from app.services.explorer_service import (
    get_explorer_record,
    list_explorer_tables,
    query_explorer_table,
)

router = APIRouter(prefix="/api/explorer", tags=["Database Explorer"])


@router.get("/tables", response_model=list[ExplorerTableSummary])
def get_tables(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[ExplorerTableSummary]:
    return list_explorer_tables(db)


@router.get("/tables/{table_name}", response_model=ExplorerTablePage)
def get_table_rows(
    table_name: str,
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ExplorerTablePage:
    return query_explorer_table(
        db,
        table_name,
        search=search,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get("/tables/{table_name}/{record_id}", response_model=ExplorerRecordDetail)
def get_table_record(
    table_name: str,
    record_id: str,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ExplorerRecordDetail:
    return get_explorer_record(db, table_name, record_id)
