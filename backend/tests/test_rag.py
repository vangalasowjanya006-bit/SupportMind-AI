from app.rag.chunker import chunk_document
from app.rag.retriever import search_knowledge_base


def test_chunk_document_preserves_sections():
    text = "# Section One\n\nContent A.\n\n## Section Two\n\nContent B."
    chunks = chunk_document(text, default_title="Doc")
    assert len(chunks) == 2
    assert chunks[0].section_title == "Section One"
    assert chunks[1].section_title == "Section Two"


def test_rag_retrieves_relevant_policy(db_session):
    hits = search_knowledge_base(db_session, "refund approval over 100 duplicate", limit=3)
    assert len(hits) >= 1
    assert hits[0]["title"] == "Refund Policy"
    assert hits[0]["score"] > 0.16


def test_rag_returns_empty_for_unrelated_query(db_session):
    hits = search_knowledge_base(db_session, "quantum teleportation banana recipe", limit=3)
    assert hits == []


def test_rag_handles_cross_model_chunks_safely(db_session):
    from app.models import DocumentChunk, KnowledgeDocument

    doc = KnowledgeDocument(
        document_id="DOC-OTHER-MODEL",
        title="Cancellation Policy",
        filename="cancellation.md",
        category="Policy",
        file_type="md",
        file_size_bytes=120,
        raw_content="Customers can cancel their subscription at any time from billing settings.",
        status="indexed",
        chunk_count=1,
        embedding_model="gemini:gemini-embedding-001",
    )
    chunk = DocumentChunk(
        chunk_id="DOC-OTHER-MODEL-C000",
        document_id="DOC-OTHER-MODEL",
        chunk_index=0,
        section_title="Cancel",
        content="Customers can cancel their subscription at any time from billing settings.",
        embedding=[0.5] * 384,
    )
    db_session.add_all([doc, chunk])
    db_session.commit()

    # Unrelated query should NOT match via fake vector similarity
    unrelated = search_knowledge_base(db_session, "quantum banana spaceship", limit=3)
    assert all(h["document_id"] != "DOC-OTHER-MODEL" for h in unrelated)

    # Matching query can still retrieve via lexical overlap safely
    related = search_knowledge_base(db_session, "cancel subscription billing settings", limit=3)
    assert any(h["document_id"] == "DOC-OTHER-MODEL" for h in related)
