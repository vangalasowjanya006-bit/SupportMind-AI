from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models import KnowledgeDocument
from app.rag.chunker import chunk_document
from app.rag.embeddings import EmbeddingService
from app.rag.parser import extract_text_from_bytes
from app.repositories.knowledge_repo import (
    create_document,
    delete_document as repo_delete_document,
    get_document_by_id,
    list_documents as repo_list_documents,
    replace_document_chunks,
)
from app.repositories.support_repo import add_audit_event
from app.schemas.knowledge import KnowledgeDocumentResponse


def doc_to_response(doc: KnowledgeDocument) -> KnowledgeDocumentResponse:
    return KnowledgeDocumentResponse(
        document_id=doc.document_id,
        title=doc.title,
        filename=doc.filename,
        category=doc.category,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        status=doc.status,
        chunk_count=doc.chunk_count,
        embedding_model=doc.embedding_model,
        error_message=doc.error_message,
        uploaded_by=doc.uploaded_by,
        created_at=doc.created_at.isoformat() if doc.created_at else None,
        updated_at=doc.updated_at.isoformat() if doc.updated_at else None,
    )


def index_document_content(db: Session, doc: KnowledgeDocument) -> KnowledgeDocument:
    try:
        chunks = chunk_document(doc.raw_content, default_title=doc.title)
        if not chunks:
            doc.status = "failed"
            doc.chunk_count = 0
            doc.error_message = "No chunks could be generated from document text."
            db.flush()
            return doc

        embedder = EmbeddingService()
        vectors, model_label = embedder.embed_texts([c.content for c in chunks])
        chunk_payloads = [
            {
                "chunk_id": f"{doc.document_id}-C{c.index:03d}",
                "chunk_index": c.index,
                "section_title": c.section_title,
                "content": c.content,
                "embedding": vec,
                "metadata": {
                    "filename": doc.filename,
                    "category": doc.category,
                    "title": doc.title,
                },
            }
            for c, vec in zip(chunks, vectors)
        ]
        count = replace_document_chunks(
            db,
            document_id=doc.document_id,
            chunks=chunk_payloads,
        )
        doc.status = "indexed"
        doc.chunk_count = count
        doc.embedding_model = model_label
        doc.error_message = None
    except Exception as exc:
        doc.status = "failed"
        doc.error_message = str(exc)
    db.flush()
    return doc


def upload_and_index_document(
    db: Session,
    *,
    filename: str,
    file_bytes: bytes,
    title: str | None = None,
    category: str = "Policy",
    uploaded_by: str | None = None,
) -> KnowledgeDocument:
    settings = get_settings()
    extracted_text, file_type = extract_text_from_bytes(
        filename=filename,
        data=file_bytes,
        max_bytes=settings.max_upload_bytes,
    )
    doc_id = f"DOC-{uuid4().hex[:10].upper()}"
    safe_name = Path(filename).name
    resolved_title = (title or Path(safe_name).stem.replace("_", " ").replace("-", " ").title()).strip()

    upload_root = Path(settings.upload_dir)
    upload_root.mkdir(parents=True, exist_ok=True)
    storage_path = upload_root / f"{doc_id}_{safe_name}"
    storage_path.write_bytes(file_bytes)

    doc = create_document(
        db,
        document_id=doc_id,
        title=resolved_title,
        filename=safe_name,
        category=category or "Policy",
        file_type=file_type,
        file_size_bytes=len(file_bytes),
        storage_path=str(storage_path),
        raw_content=extracted_text,
        uploaded_by=uploaded_by,
    )
    index_document_content(db, doc)
    add_audit_event(
        db,
        case_id=None,
        actor=uploaded_by or "system",
        actor_role="admin",
        event_type="knowledge_document_uploaded",
        details={
            "document_id": doc.document_id,
            "filename": doc.filename,
            "status": doc.status,
            "chunk_count": doc.chunk_count,
        },
    )
    db.commit()
    return doc


def list_knowledge_documents(db: Session) -> list[KnowledgeDocument]:
    return repo_list_documents(db)


def reprocess_knowledge_document(
    db: Session,
    *,
    document_id: str,
    actor: str,
) -> KnowledgeDocument:
    doc = get_document_by_id(db, document_id)
    if doc is None:
        raise NotFoundError(f"Document '{document_id}' not found.")
    index_document_content(db, doc)
    add_audit_event(
        db,
        case_id=None,
        actor=actor,
        actor_role="admin",
        event_type="knowledge_document_reprocessed",
        details={
            "document_id": doc.document_id,
            "status": doc.status,
            "chunk_count": doc.chunk_count,
        },
    )
    db.commit()
    return doc


def delete_knowledge_document(
    db: Session,
    *,
    document_id: str,
    actor: str,
) -> None:
    doc = get_document_by_id(db, document_id)
    if doc is None:
        raise NotFoundError(f"Document '{document_id}' not found.")
    storage_path = doc.storage_path
    filename = doc.filename
    repo_delete_document(db, doc)
    add_audit_event(
        db,
        case_id=None,
        actor=actor,
        actor_role="admin",
        event_type="knowledge_document_deleted",
        details={"document_id": document_id, "filename": filename},
    )
    db.commit()
    if storage_path:
        try:
            Path(storage_path).unlink(missing_ok=True)
        except OSError:
            pass
