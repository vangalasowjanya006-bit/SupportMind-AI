from pydantic import BaseModel, Field


class KnowledgeDocumentResponse(BaseModel):
    document_id: str
    title: str
    filename: str
    category: str
    file_type: str
    file_size_bytes: int
    status: str
    chunk_count: int
    embedding_model: str | None = None
    error_message: str | None = None
    uploaded_by: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=5, ge=1, le=20)


class KnowledgeSearchResult(BaseModel):
    document_id: str
    chunk_id: str
    title: str
    category: str
    section: str | None = None
    content: str
    score: float
