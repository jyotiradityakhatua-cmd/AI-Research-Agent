import os
import logging
from pathlib import Path
from typing import List, Dict, Any
from app.rag.chunker import chunker
from app.rag.chroma_store import chroma_store
from app.database.metadata_db import metadata_db

logger = logging.getLogger(__name__)

class IngestionPipeline:
    def ingest_report(
        self,
        user_id: str,
        report_id: str,
        topic: str,
        markdown_content: str,
        sources: List[Dict[str, Any]]
    ) -> int:
        """
        Ingests a generated Markdown report and its source documents into ChromaDB.
        """
        report_metadata = {
            "user_id": user_id,
            "doc_id": report_id,
            "topic": topic,
            "source_type": "generated_report",
            "doc_title": f"Research Report: {topic}"
        }
        
        # 1. Chunk and prepare report content
        report_chunks = chunker.split_text(markdown_content, report_metadata)
        
        # 2. Chunk and prepare source documents
        source_chunks = []
        for src in sources:
            src_text = src.get("content") or src.get("snippet") or ""
            if src_text.strip():
                src_meta = {
                    "user_id": user_id,
                    "doc_id": f"{report_id}_src_{hash(src.get('url', '')) % 100000}",
                    "topic": topic,
                    "source_type": "web_source",
                    "url": src.get("url", ""),
                    "doc_title": src.get("title", "Web Source")
                }
                source_chunks.extend(chunker.split_text(src_text, src_meta))

        all_chunks = report_chunks + source_chunks
        added_count = chroma_store.add_chunks(user_id, all_chunks)
        
        logger.info(f"Ingested report {report_id} with {added_count} total chunks into ChromaDB for user {user_id}")
        return added_count

    def ingest_text_document(
        self,
        user_id: str,
        doc_id: str,
        filename: str,
        text_content: str,
        file_type: str = "pdf"
    ) -> int:
        """
        Ingests uploaded text or PDF extracted content.
        """
        meta = {
            "user_id": user_id,
            "doc_id": doc_id,
            "filename": filename,
            "source_type": f"user_upload_{file_type}",
            "doc_title": filename
        }
        chunks = chunker.split_text(text_content, meta)
        added_count = chroma_store.add_chunks(user_id, chunks)
        
        metadata_db.save_document(
            doc_id=doc_id,
            user_id=user_id,
            filename=filename,
            file_path="",
            file_type=file_type,
            chunk_count=added_count
        )
        return added_count

ingestion_pipeline = IngestionPipeline()
