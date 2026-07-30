from typing import List, Dict, Any, Tuple
from app.config import settings
from app.rag.chroma_store import chroma_store

class RAGRetriever:
    def retrieve(
        self,
        user_id: str,
        query: str,
        top_k: int = settings.TOP_K_CHUNKS,
        threshold: float = settings.SIMILARITY_SCORE_THRESHOLD
    ) -> Tuple[List[Dict[str, Any]], bool, float]:
        """
        Retrieves relevant vector chunks from ChromaDB for user_id.
        Returns: (chunks, meets_threshold, highest_similarity_score)
        """
        raw_results = chroma_store.query(user_id=user_id, query_text=query, n_results=top_k)
        
        if not raw_results:
            return [], False, 0.0

        highest_score = max(r.get("similarity_score", 0.0) for r in raw_results)
        valid_chunks = [r for r in raw_results if r.get("similarity_score", 0.0) >= threshold]
        
        meets_threshold = len(valid_chunks) > 0 and highest_score >= threshold
        
        return valid_chunks, meets_threshold, highest_score

rag_retriever = RAGRetriever()
