import re
from typing import List, Dict, Any
from app.config import settings

class RecursiveChunker:
    def __init__(self, chunk_size: int = settings.CHUNK_SIZE, chunk_overlap: int = settings.CHUNK_OVERLAP):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, text: str, metadata: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        if not text or not text.strip():
            return []

        metadata = metadata or {}
        
        # Split by double newline (paragraphs/headers) first, then single newline, then spaces
        paragraphs = re.split(r'\n\s*\n', text)
        chunks = []
        current_chunk = ""
        current_header = ""

        for paragraph in paragraphs:
            clean_p = paragraph.strip()
            if not clean_p:
                continue

            # Track section headers (e.g. # Header or ## Section)
            header_match = re.match(r'^(#{1,6}\s+.+)$', clean_p, re.MULTILINE)
            if header_match:
                current_header = header_match.group(1).replace('#', '').strip()

            if len(current_chunk) + len(clean_p) + 2 <= self.chunk_size:
                current_chunk += ("\n\n" + clean_p) if current_chunk else clean_p
            else:
                if current_chunk:
                    chunk_meta = dict(metadata)
                    if current_header:
                        chunk_meta["section_header"] = current_header
                    chunks.append({
                        "text": current_chunk.strip(),
                        "metadata": chunk_meta
                    })
                
                # Handle oversized paragraphs
                if len(clean_p) > self.chunk_size:
                    sub_parts = self._split_large_paragraph(clean_p)
                    for part in sub_parts:
                        chunk_meta = dict(metadata)
                        if current_header:
                            chunk_meta["section_header"] = current_header
                        chunks.append({
                            "text": part.strip(),
                            "metadata": chunk_meta
                        })
                    current_chunk = ""
                else:
                    # Apply overlap from end of previous chunk if available
                    overlap_text = current_chunk[-self.chunk_overlap:] if len(current_chunk) > self.chunk_overlap else ""
                    current_chunk = (overlap_text + "\n\n" + clean_p).strip() if overlap_text else clean_p

        if current_chunk:
            chunk_meta = dict(metadata)
            if current_header:
                chunk_meta["section_header"] = current_header
            chunks.append({
                "text": current_chunk.strip(),
                "metadata": chunk_meta
            })

        return chunks

    def _split_large_paragraph(self, text: str) -> List[str]:
        words = text.split()
        sub_chunks = []
        current_words = []
        current_length = 0

        for word in words:
            if current_length + len(word) + 1 > self.chunk_size:
                sub_chunks.append(" ".join(current_words))
                current_words = current_words[-15:]  # overlap words
                current_length = sum(len(w) + 1 for w in current_words)

            current_words.append(word)
            current_length += len(word) + 1

        if current_words:
            sub_chunks.append(" ".join(current_words))

        return sub_chunks

chunker = RecursiveChunker()
