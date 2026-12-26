from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.database.session import get_db
from app.models import User
from app.rag.retriever import search_knowledge_base
from app.schemas.knowledge import (
    KnowledgeDocumentResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResult,
)
from app.services.knowledge_service import (
    delete_knowledge_document,
    doc_to_response,
    list_knowledge_documents,
    reprocess_knowledge_document,
    upload_and_index_document,
)

router = APIRouter(prefix="/api/knowledge", tags=["Knowledge Base"])


@router.get("/documents", response_model=list[KnowledgeDocumentResponse])
def list_documents(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[KnowledgeDocumentResponse]:
    return [doc_to_response(doc) for doc in list_knowledge_documents(db)]


@router.post(
    "/documents",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    category: str = Form(default="Policy"),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> KnowledgeDocumentResponse:
    content = await file.read()
    doc = upload_and_index_document(
        db,
        filename=file.filename or "uploaded_document.txt",
        file_bytes=content,
        title=title,
        category=category,
        uploaded_by=admin_user.email,
    )
    return doc_to_response(doc)


@router.post(
    "/documents/{document_id}/reprocess",
    response_model=KnowledgeDocumentResponse,
)
def reprocess_document(
    document_id: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> KnowledgeDocumentResponse:
    doc = reprocess_knowledge_document(
        db, document_id=document_id, actor=admin_user.email
    )
    return doc_to_response(doc)


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> None:
    delete_knowledge_document(
        db, document_id=document_id, actor=admin_user.email
    )


@router.post("/search", response_model=list[KnowledgeSearchResult])
def search_documents(
    payload: KnowledgeSearchRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[KnowledgeSearchResult]:
    hits = search_knowledge_base(db, payload.query, limit=payload.limit)
    return [
        KnowledgeSearchResult(
            document_id=h["document_id"],
            chunk_id=h["chunk_id"],
            title=h["title"],
            category=h["category"],
            section=h.get("section"),
            content=h["content"],
            score=h["score"],
        )
        for h in hits
    ]
