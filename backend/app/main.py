from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    approvals,
    audit,
    auth,
    customers,
    dashboard,
    demo,
    explorer,
    finance,
    knowledge,
    notifications,
    payments,
    recommendations,
    refunds,
    reports,
    support,
    system,
    transactions,
)
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.database.session import Base, ensure_pgvector_extension, get_engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_application: FastAPI):
    configure_logging()
    settings = get_settings()
    if settings.resolved_database_url:
        try:
            ensure_pgvector_extension()
            Base.metadata.create_all(bind=get_engine())
            logger.info("Database schema verified successfully.")
        except Exception as exc:
            logger.warning(
                "Database initialization skipped at startup (%s). "
                "Verify DATABASE_URL / POSTGRES_* settings and PostgreSQL availability.",
                exc,
            )
    else:
        logger.warning("DATABASE_URL is not set; starting API without active DB connection.")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        description=(
            "Enterprise AI-powered customer support platform built with FastAPI, "
            "LangGraph, Gemini/Groq, PostgreSQL + pgvector RAG, and FastMCP."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    application.include_router(system.router)
    application.include_router(demo.router)
    application.include_router(auth.router)
    application.include_router(customers.router)
    application.include_router(finance.router)
    application.include_router(support.router)
    application.include_router(approvals.router)
    application.include_router(knowledge.router)
    application.include_router(dashboard.router)
    application.include_router(reports.router)
    application.include_router(explorer.router)
    application.include_router(payments.router)
    application.include_router(transactions.router)
    application.include_router(refunds.router)
    application.include_router(recommendations.router)
    application.include_router(notifications.router)
    application.include_router(audit.router)

    return application


app = create_app()
