from typing import List, Dict, Any

class RAGReranker:
    def rerank(self, chunks: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
        if not chunks:
            return []

        # Deduplicate chunks based on text content
        seen_texts = set()
        unique_chunks = []
        for c in chunks:
            text_snippet = c["text"][:100]
            if text_snippet not in seen_texts:
                seen_texts.add(text_snippet)
                unique_chunks.append(c)

        # Sort by similarity score descending
        sorted_chunks = sorted(unique_chunks, key=lambda x: x.get("similarity_score", 0.0), reverse=True)
        return sorted_chunks

rag_reranker = RAGReranker()
