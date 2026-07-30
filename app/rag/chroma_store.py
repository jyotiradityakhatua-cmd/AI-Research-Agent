import logging
import chromadb
from chromadb.config import Settings as ChromaSettings
from typing import List, Dict, Any, Optional
from app.config import settings
from app.rag.embeddings import embedding_service

logger = logging.getLogger(__name__)

class ChromaStoreManager:
    def __init__(self, db_dir=None):
        self.db_dir = str(db_dir or settings.VECTOR_DB_DIR)
        self.client = chromadb.PersistentClient(path=self.db_dir)

    def get_user_collection(self, user_id: str):
        safe_user_id = "".join([c if c.isalnum() else "_" for c in user_id]).lower()
        collection_name = f"user_{safe_user_id}"
        return self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )

    def add_chunks(self, user_id: str, chunks: List[Dict[str, Any]]) -> int:
        if not chunks:
            return 0

        collection = self.get_user_collection(user_id)
        
        texts = [c["text"] for c in chunks]
        metadatas = [c.get("metadata", {}) for c in chunks]
        ids = [f"{c['metadata'].get('doc_id', 'doc')}_{idx}_{hash(c['text']) % 1000000}" for idx, c in enumerate(chunks)]

        embeddings = embedding_service.embed_texts(texts)

        collection.add(
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )

        logger.info(f"Added {len(chunks)} chunks to collection user_{user_id}")
        return len(chunks)

    def query(
        self,
        user_id: str,
        query_text: str,
        n_results: int = settings.TOP_K_CHUNKS,
        where_filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        collection = self.get_user_collection(user_id)
        if collection.count() == 0:
            return []

        query_embedding = embedding_service.embed_query(query_text)
        
        kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": min(n_results, collection.count()),
            "include": ["documents", "metadatas", "distances"]
        }
        if where_filter:
            kwargs["where"] = where_filter

        results = collection.query(**kwargs)
        
        formatted_results = []
        if results and results.get("documents") and len(results["documents"]) > 0:
            docs = results["documents"][0]
            metas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(docs)
            distances = results["distances"][0] if results.get("distances") else [1.0] * len(docs)

            for doc, meta, dist in zip(docs, metas, distances):
                # Cosine distance to similarity score: similarity = 1 - distance
                similarity_score = round(max(0.0, 1.0 - dist), 4)
                formatted_results.append({
                    "text": doc,
                    "metadata": meta,
                    "similarity_score": similarity_score
                })

        return formatted_results

    def get_stats(self, user_id: str) -> Dict[str, Any]:
        collection = self.get_user_collection(user_id)
        total_chunks = collection.count()
        return {
            "user_id": user_id,
            "collection_name": collection.name,
            "total_chunks": total_chunks
        }

chroma_store = ChromaStoreManager()
