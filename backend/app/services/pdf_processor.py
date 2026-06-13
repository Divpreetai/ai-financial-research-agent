from typing import Any, Dict, List

from pypdf import PdfReader


def parse_pdf(file_path: str) -> List[Dict[str, Any]]:
    """
    Parses a PDF file and extracts text page by page.
    """
    reader = PdfReader(file_path)
    pages = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        pages.append(
            {
                "page_num": i + 1,
                "text": text,
            }
        )
    return pages


def chunk_text(
    pages: List[Dict[str, Any]],
    chunk_size: int = 1500,
    chunk_overlap: int = 300,
) -> List[Dict[str, Any]]:
    """
    Chunks page text using a sliding window and prefixes chunks with page references.
    """
    chunks = []
    chunk_index = 0

    for page in pages:
        text = page["text"]
        page_num = page["page_num"]

        if not text.strip():
            continue

        start = 0
        text_len = len(text)

        while start < text_len:
            # Calculate end index
            end = min(start + chunk_size, text_len)
            content = text[start:end]

            # Append chunk with metadata
            chunks.append(
                {
                    "chunk_index": chunk_index,
                    "content": f"[Page {page_num}] {content.strip()}",
                    "page_num": page_num,
                }
            )
            chunk_index += 1

            # Check if we reached the end of the page text
            if end >= text_len:
                break

            # Slide window
            start += chunk_size - chunk_overlap

    return chunks
