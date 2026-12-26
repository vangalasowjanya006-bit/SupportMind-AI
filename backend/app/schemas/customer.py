from pydantic import BaseModel


class CustomerResponse(BaseModel):
    customer_id: str
    name: str
    email: str | None = None
    plan: str = "Standard Monthly"
    status: str
    data_source: str = "real"
    created_at: str | None = None


class TransactionResponse(BaseModel):
    transaction_id: str
    customer_id: str
    customer_name: str | None = None
    amount: float
    currency: str = "USD"
    transaction_type: str
    description: str | None = None
    payment_method: str | None = None
    status: str
    reference_id: str | None = None
    provider_reference: str | None = None
    is_sandbox: bool = False
    refunded_amount: float = 0.0
    created_at: str | None = None
    updated_at: str | None = None


class CustomerProfileDetailResponse(CustomerResponse):
    transaction_count: int = 0
    total_completed_spend: float = 0.0
    case_count: int = 0
    transactions: list[TransactionResponse] = []
