from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.support import (
    AgentUserResponse,
    AiSuggestionResponse,
    AssistantChatRequest,
    AssistantChatResponse,
    CaseDetailResponse,
    CaseListItemResponse,
    CaseMessageRequest,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    ConvertConversationToCaseRequest,
    CreateCaseRequest,
    SendMessageRequest,
    SubmitComplaintRequest,
    SupportSubmitResponse,
    UpdateCaseStatusRequest,
)
from pydantic import BaseModel, Field
from typing import Literal


class AdminCaseDecisionRequest(BaseModel):
    decision: Literal["approve_resolve", "reject_resolve", "request_info", "escalate"]
    reason: str = Field(default="", max_length=2000)


from app.services.support_service import (
    add_case_message,
    apply_admin_case_decision,
    assistant_chat,
    convert_conversation_to_case,
    create_manual_case,
    get_case_detail,
    get_conversation_detail,
    list_available_agents,
    list_cases_for_user,
    list_conversations_for_user,
    process_complaint,
    suggest_case_resolution,
    update_case_status,
)

router = APIRouter(prefix="/api", tags=["Support & Conversations"])


def _parse_iso_date(value: str | None, end_of_day: bool = False) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if end_of_day and len(value) == 10:
            dt = dt.replace(hour=23, minute=59, second=59)
        return dt
    except ValueError:
        return None


@router.get("/admin/agents", response_model=list[AgentUserResponse])
def get_agents(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[AgentUserResponse]:
    return list_available_agents(db)


@router.post("/assistant/chat", response_model=AssistantChatResponse)
def chat_with_assistant(
    payload: AssistantChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AssistantChatResponse:
    return assistant_chat(
        db,
        user=current_user,
        conversation_id=payload.conversation_id,
        message=payload.message,
    )


@router.post(
    "/support/complaints",
    response_model=SupportSubmitResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_complaint(
    payload: SubmitComplaintRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SupportSubmitResponse:
    return process_complaint(
        db,
        user=current_user,
        customer_id=payload.customer_id,
        conversation_id=payload.conversation_id,
        title=payload.title,
        message=payload.message,
    )


@router.get("/cases", response_model=list[CaseListItemResponse])
def list_cases(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    search: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CaseListItemResponse]:
    return list_cases_for_user(
        db,
        user=current_user,
        status_filter=status_filter,
        category_filter=category,
        priority_filter=priority,
        search=search,
        date_from=_parse_iso_date(date_from),
        date_to=_parse_iso_date(date_to, end_of_day=True),
        limit=limit,
        offset=offset,
    )


@router.post(
    "/cases",
    response_model=CaseDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_case(
    payload: CreateCaseRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseDetailResponse:
    return create_manual_case(
        db,
        user=current_user,
        customer_id=payload.customer_id,
        transaction_id=payload.transaction_id,
        title=payload.title,
        category=payload.category,
        issue_type=payload.issue_type,
        message=payload.message,
        priority=payload.priority,
    )


@router.get("/cases/{case_id}", response_model=CaseDetailResponse)
def get_case(
    case_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseDetailResponse:
    return get_case_detail(db, case_id=case_id, user=current_user)


@router.post("/cases/{case_id}/messages", response_model=CaseDetailResponse)
def post_case_message(
    case_id: str,
    payload: CaseMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseDetailResponse:
    return add_case_message(
        db,
        case_id=case_id,
        user=current_user,
        message=payload.message,
        new_status=payload.new_status if current_user.role == "admin" else None,
    )


@router.post("/cases/{case_id}/ai-suggest", response_model=AiSuggestionResponse)
def ai_suggest_for_case(
    case_id: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> AiSuggestionResponse:
    return suggest_case_resolution(db, case_id=case_id, admin_user=admin_user)


@router.post("/cases/{case_id}/decision", response_model=CaseDetailResponse)
def post_case_decision(
    case_id: str,
    payload: AdminCaseDecisionRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> CaseDetailResponse:
    return apply_admin_case_decision(
        db,
        case_id=case_id,
        decision=payload.decision,
        reason=payload.reason,
        admin_user=admin_user,
    )


@router.patch("/cases/{case_id}/status", response_model=CaseDetailResponse)
def patch_case_status(
    case_id: str,
    payload: UpdateCaseStatusRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> CaseDetailResponse:
    fields_set = payload.model_fields_set
    return update_case_status(
        db,
        case_id=case_id,
        new_status=payload.status,
        priority=payload.priority,
        note=payload.note,
        resolution_note=payload.resolution_note if "resolution_note" in fields_set else None,
        assigned_to_user_id=payload.assigned_to_user_id,
        update_assignment=("assigned_to_user_id" in fields_set),
        actor=admin_user,
    )


@router.get("/conversations", response_model=list[ConversationSummaryResponse])
def list_conversations(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ConversationSummaryResponse]:
    return list_conversations_for_user(db, user=current_user, limit=limit)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
)
def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationDetailResponse:
    return get_conversation_detail(
        db, conversation_id=conversation_id, user=current_user
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=SupportSubmitResponse,
)
def send_conversation_message(
    conversation_id: str,
    payload: SendMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SupportSubmitResponse:
    return process_complaint(
        db,
        user=current_user,
        customer_id=None,
        conversation_id=conversation_id,
        message=payload.message,
    )


@router.post(
    "/conversations/{conversation_id}/create-case",
    response_model=CaseDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_case_from_conversation(
    conversation_id: str,
    payload: ConvertConversationToCaseRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseDetailResponse:
    return convert_conversation_to_case(
        db,
        conversation_id=conversation_id,
        user=current_user,
        title=payload.title,
        category=payload.category,
        priority=payload.priority,
        description=payload.description,
    )
