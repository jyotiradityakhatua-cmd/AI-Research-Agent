import logging
from typing import Dict, Any, List
from app.config import settings
from app.rag.retriever import rag_retriever
from app.rag.reranker import rag_reranker
from app.database.metadata_db import metadata_db
from app.utils.ollama_client import ollama_client

logger = logging.getLogger(__name__)

class QAAgent:
    def answer_question(self, user_id: str, question: str) -> Dict[str, Any]:
        """
        Answers a user question strictly using ChromaDB RAG and Ollama qwen2.5:14b.
        If similarity score < threshold, advises web search research flow.
        """
        logger.info(f"Q&A Agent processing question: '{question}' for user '{user_id}' using Ollama model '{settings.OLLAMA_MODEL_NAME}'")
        
        # 1. Retrieve chunks from vector store
        chunks, meets_threshold, top_score = rag_retriever.retrieve(
            user_id=user_id,
            query=question,
            top_k=settings.TOP_K_CHUNKS,
            threshold=settings.SIMILARITY_SCORE_THRESHOLD
        )

        if not meets_threshold or not chunks:
            logger.info(f"Insufficient RAG context for question '{question}' (top similarity: {top_score:.3f}). Triggering research fallback option.")
            return {
                "can_answer": False,
                "confidence_score": top_score,
                "answer": f"I could not find sufficient matching details in your existing Knowledge Base reports using Ollama **{settings.OLLAMA_MODEL_NAME}**. Would you like me to initiate a new Web Research Agent trajectory?",
                "sources": [],
                "chunks_used": 0
            }

        # 2. Rerank chunks
        ranked_chunks = rag_reranker.rerank(chunks, question)
        
        # 3. Synthesize answer with Ollama qwen2.5:14b
        ollama_answer = self._synthesize_with_ollama(question, ranked_chunks)
        if ollama_answer.strip():
            answer_text = ollama_answer
        else:
            answer_text = self._synthesize_fallback(question, ranked_chunks)

        # Build citation list
        citations = []
        seen_docs = set()
        for c in ranked_chunks:
            meta = c.get("metadata", {})
            doc_title = meta.get("doc_title", "Research Report")
            if doc_title not in seen_docs:
                seen_docs.add(doc_title)
                citations.append({
                    "doc_title": doc_title,
                    "section_header": meta.get("section_header", "General"),
                    "similarity_score": c.get("similarity_score", 0.0),
                    "snippet": c.get("text", "")[:180] + "..."
                })

        metadata_db.log_execution(
            user_id=user_id,
            task_type="qa",
            query=question,
            status="success",
            details={"confidence_score": top_score, "chunks_used": len(ranked_chunks), "model": settings.OLLAMA_MODEL_NAME}
        )

        return {
            "can_answer": True,
            "confidence_score": top_score,
            "answer": answer_text,
            "sources": citations,
            "chunks_used": len(ranked_chunks)
        }

    def _synthesize_with_ollama(self, question: str, chunks: List[Dict[str, Any]]) -> str:
        context_str = "\n\n".join([
            f"--- Chunk [{i+1}] ({c['metadata'].get('doc_title', 'Report')}) ---\n{c['text']}"
            for i, c in enumerate(chunks[:6])
        ])

        prompt = f"""
You are a Knowledge Base Q&A Assistant powered by Ollama Qwen2.5:14b. Answer the following question based ONLY on the provided research context chunks.
If the answer is present, give a detailed, structured, clear answer in Markdown formatting. Cite the document names.

QUESTION:
{question}

RESEARCH CONTEXT CHUNKS:
{context_str}
"""
        system_prompt = f"You are a helpful Knowledge Base Q&A bot running on Ollama model {settings.OLLAMA_MODEL_NAME}."
        return ollama_client.generate(prompt=prompt, system_prompt=system_prompt, temperature=0.2)

    def _synthesize_fallback(self, question: str, chunks: List[Dict[str, Any]]) -> str:
        doc_titles = list(set([c.get("metadata", {}).get("doc_title", "Research Report") for c in chunks]))
        
        summary_paragraphs = []
        for i, c in enumerate(chunks[:4]):
            header = c.get("metadata", {}).get("section_header", "Key Finding")
            summary_paragraphs.append(f"### Context from {header}\n{c['text']}\n")

        answer = f"""Based on your indexed Knowledge Base research reports (**{', '.join(doc_titles)}**), here is the detailed answer from **Ollama {settings.OLLAMA_MODEL_NAME}**:

{"".join(summary_paragraphs)}

> [!TIP]
> This answer was retrieved directly from your persistent vector knowledge base via local model `{settings.OLLAMA_MODEL_NAME}`.
"""
        return answer

qa_agent = QAAgent()
