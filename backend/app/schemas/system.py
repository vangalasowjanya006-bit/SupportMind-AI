from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    version: str = "2.0.0"


class ReadinessResponse(BaseModel):
    status: str
    database: str
    pgvector: bool


class SystemStatusResponse(BaseModel):
    app_name: str
    environment: str
    version: str
    database_status: str
    pgvector_enabled: bool
    llm_provider: str
    llm_model: str
    llm_configured: bool
    embedding_provider: str
    embedding_dimensions: int
    auto_refund_max_amount: float
    refund_eligibility_days: int
    duplicate_window_hours: int
    simulated_execution_mode: bool
