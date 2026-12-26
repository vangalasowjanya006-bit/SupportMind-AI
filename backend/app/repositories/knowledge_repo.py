import json

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import DocumentChunk, KnowledgeDocument


def create_document(
    db: Session,
    *,
    document_id: str,
    title: str,
    filename: str,
    category: str,
    file_type: str,
    file_size_bytes: int,
    storage_path: str | None,
    raw_content: str,
    uploaded_by: str | None,
) -> KnowledgeDocument:
    doc = KnowledgeDocument(
        document_id=document_id,
        title=title.strip(),
        filename=filename,
        category=category,
        file_type=file_type,
        file_size_bytes=file_size_bytes,
        storage_path=storage_path,
        raw_content=raw_content,
        status="pending",
        uploaded_by=uploaded_by,
    )
    db.add(doc)
    db.flush()
    return doc


def get_document_by_id(db: Session, document_id: str) -> KnowledgeDocument | None:
    return db.scalar(
        select(KnowledgeDocument).where(KnowledgeDocument.document_id == document_id)
    )


def get_document_by_filename(db: Session, filename: str) -> KnowledgeDocument | None:
    return db.scalar(
        select(KnowledgeDocument).where(KnowledgeDocument.filename == filename)
    )


def list_documents(db: Session) -> list[KnowledgeDocument]:
    stmt = select(KnowledgeDocument).order_by(
        KnowledgeDocument.created_at.desc(), KnowledgeDocument.id.desc()
    )
    return list(db.scalars(stmt).all())


def count_indexed_documents(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(KnowledgeDocument.id)).where(
                KnowledgeDocument.status == "indexed"
            )
        )
        or 0
    )


def replace_document_chunks(
    db: Session,
    *,
    document_id: str,
    chunks: list[dict],
) -> int:
    db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
    for item in chunks:
        chunk = DocumentChunk(
            chunk_id=item["chunk_id"],
            document_id=document_id,
            chunk_index=item["chunk_index"],
            section_title=item.get("section_title"),
            content=item["content"],
            embedding=item.get("embedding"),
            metadata_json=json.dumps(item.get("metadata", {}), sort_keys=True),
        )
        db.add(chunk)
    db.flush()
    return len(chunks)


def delete_document(db: Session, doc: KnowledgeDocument) -> None:
    db.delete(doc)
    db.flush()


def list_all_chunks_with_docs(
    db: Session,
) -> list[tuple[DocumentChunk, KnowledgeDocument]]:
    stmt = (
        select(DocumentChunk, KnowledgeDocument)
        .join(
            KnowledgeDocument,
            DocumentChunk.document_id == KnowledgeDocument.document_id,
        )
        .where(KnowledgeDocument.status == "indexed")
    )
    return list(db.execute(stmt).all())
