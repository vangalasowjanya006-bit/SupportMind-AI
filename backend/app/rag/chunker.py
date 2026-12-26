import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")


@dataclass
class TextChunk:
    index: int
    section_title: str | None
    content: str


def chunk_document(
    text: str,
    *,
    default_title: str | None = None,
    chunk_size: int = 900,
    overlap: int = 150,
) -> list[TextChunk]:
    """Split text along markdown headings and paragraphs with soft overlap."""
    lines = text.splitlines()
    sections: list[tuple[str | None, list[str]]] = []
    current_title = default_title
    current_lines: list[str] = []

    for line in lines:
        heading_match = _HEADING_RE.match(line.strip())
        if heading_match:
            if current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    sections.append((current_title, [body]))
                current_lines = []
            current_title = heading_match.group(2).strip()
        else:
            current_lines.append(line)

    if current_lines:
        body = "\n".join(current_lines).strip()
        if body:
            sections.append((current_title, [body]))

    if not sections and text.strip():
        sections = [(default_title, [text.strip()])]

    chunks: list[TextChunk] = []
    chunk_idx = 0

    for section_title, bodies in sections:
        full_body = "\n\n".join(bodies).strip()
        if len(full_body) <= chunk_size:
            chunks.append(
                TextChunk(
                    index=chunk_idx,
                    section_title=section_title,
                    content=full_body,
                )
            )
            chunk_idx += 1
            continue

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", full_body) if p.strip()]
        buffer = ""
        for para in paragraphs:
            candidate = f"{buffer}\n\n{para}".strip() if buffer else para
            if len(candidate) <= chunk_size:
                buffer = candidate
            else:
                if buffer:
                    chunks.append(
                        TextChunk(
                            index=chunk_idx,
                            section_title=section_title,
                            content=buffer,
                        )
                    )
                    chunk_idx += 1
                    tail = buffer[-overlap:].strip() if overlap > 0 else ""
                    buffer = f"{tail}\n\n{para}".strip() if tail else para
                else:
                    # Single paragraph exceeds chunk_size — hard slice with overlap
                    start = 0
                    while start < len(para):
                        part = para[start : start + chunk_size].strip()
                        if part:
                            chunks.append(
                                TextChunk(
                                    index=chunk_idx,
                                    section_title=section_title,
                                    content=part,
                                )
                            )
                            chunk_idx += 1
                        if start + chunk_size >= len(para):
                            break
                        start += max(chunk_size - overlap, 1)
                    buffer = ""
        if buffer:
            chunks.append(
                TextChunk(
                    index=chunk_idx,
                    section_title=section_title,
                    content=buffer,
                )
            )
            chunk_idx += 1

    return chunks
