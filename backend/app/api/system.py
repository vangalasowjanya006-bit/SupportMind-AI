from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.agents.llm_provider import get_provider_status
from app.api.deps import require_admin
from app.core.config import get_settings
from app.database.session import check_database_connection, get_engine
from app.models import User
from app.schemas.system import HealthResponse, ReadinessResponse, SystemStatusResponse

router = APIRouter(tags=["System"])


def _check_pgvector() -> bool:
    try:
        engine = get_engine()
        if engine.dialect.name != "postgresql":
            return False
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).first()
            return row is not None
    except Exception:
        return False


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        environment=settings.app_env,
    )


@router.get("/ready", response_model=ReadinessResponse)
def readiness():
    ok, db_status = check_database_connection()
    pgvec = _check_pgvector() if ok else False
    payload = ReadinessResponse(
        status="ready" if ok else "not_ready",
        database=db_status,
        pgvector=pgvec,
    )
    if not ok:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
        )
    return payload


@router.get("/api/system/status", response_model=SystemStatusResponse)
def system_status(_admin: User = Depends(require_admin)) -> SystemStatusResponse:
    settings = get_settings()
    ok, db_status = check_database_connection()
    pgvec = _check_pgvector() if ok else False
    llm_info = get_provider_status(settings)
    return SystemStatusResponse(
        app_name=settings.app_name,
        environment=settings.app_env,
        version="2.0.0",
        database_status=db_status,
        pgvector_enabled=pgvec,
        llm_provider=llm_info["provider"],
        llm_model=llm_info["model"],
        llm_configured=llm_info["configured"],
        embedding_provider=settings.resolved_embedding_provider,
        embedding_dimensions=settings.embedding_dimensions,
        auto_refund_max_amount=settings.auto_refund_max_amount,
        refund_eligibility_days=settings.refund_eligibility_days,
        duplicate_window_hours=settings.duplicate_window_hours,
        simulated_execution_mode=settings.simulated_execution_mode,
    )
