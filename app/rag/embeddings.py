import logging
import httpx
from typing import List
from app.config import settings

logger = logging.getLogger(__name__)

class EmbeddingService:
    def __init__(self, model_name: str = settings.EMBEDDING_MODEL_NAME):
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info(f"Loading SentenceTransformer model: {self.model_name} from HuggingFace/SentenceTransformers")
                self._model = SentenceTransformer(self.model_name)
            except Exception as e:
                logger.error(f"Error loading SentenceTransformer: {e}")
                raise e
        return self._model

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """
        Generates 384-dimensional vector embeddings for input text chunks.
        Tries local SentenceTransformers first, with fallback to Ollama embeddings API.
        """
        if not texts:
            return []

        # 1. Try Local SentenceTransformer (all-MiniLM-L6-v2)
        try:
            model = self._get_model()
            embeddings = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
            return embeddings.tolist()
        except Exception as e:
            logger.warning(f"SentenceTransformer local model unavailable, attempting Ollama embeddings API fallback: {e}")

        # 2. Ollama Embeddings API Fallback
        return self._embed_with_ollama(texts)

    def embed_query(self, query: str) -> List[float]:
        return self.embed_texts([query])[0]

    def _embed_with_ollama(self, texts: List[str]) -> List[List[float]]:
        embeddings = []
        url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/embeddings"
        
        with httpx.Client(timeout=30.0) as client:
            for text in texts:
                try:
                    payload = {"model": settings.OLLAMA_MODEL_NAME, "prompt": text}
                    res = client.post(url, json=payload)
                    if res.status_code == 200:
                        data = res.json()
                        embeddings.append(data.get("embedding", []))
                    else:
                        embeddings.append([0.0] * 384)
                except Exception:
                    embeddings.append([0.0] * 384)

        return embeddings

embedding_service = EmbeddingService()
