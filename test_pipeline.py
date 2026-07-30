import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from app.agents.report_agent import full_research_orchestrator
from app.agents.qa_agent import qa_agent
from app.rag.chroma_store import chroma_store
from app.database.metadata_db import metadata_db

def run_test():
    print("==================================================")
    print("1. RUNNING END-TO-END RESEARCH PIPELINE TRAJECTORY")
    print("==================================================")
    topic = "AI Multi-Agent Collaboration Paradigms"
    user_id = "user_101"

    def progress_callback(stage, percent):
        print(f"[{percent}%] Stage: {stage}")

    res = full_research_orchestrator.run_research_pipeline(
        topic=topic,
        user_id=user_id,
        progress_callback=progress_callback
    )

    print("\n✓ Research Pipeline Completed Successfully!")
    print(f"  - Report ID: {res['report_id']}")
    print(f"  - Title: {res['title']}")
    print(f"  - Markdown File: {res['markdown_path']}")
    print(f"  - PDF File: {res['pdf_path']}")
    print(f"  - Ingested Vector Chunks: {res['chunk_count']}")

    assert os.path.exists(res["markdown_path"]), "Markdown file should exist!"
    assert os.path.exists(res["pdf_path"]), "PDF file should exist!"
    assert res["chunk_count"] > 0, "Vector chunks should be > 0!"

    print("\n==================================================")
    print("2. VERIFYING CHROMADB VECTOR STORE INDEXING")
    print("==================================================")
    stats = chroma_store.get_stats(user_id)
    print(f"  - User Collection: {stats['collection_name']}")
    print(f"  - Total Chunks in ChromaDB: {stats['total_chunks']}")
    assert stats["total_chunks"] >= res["chunk_count"]

    print("\n==================================================")
    print("3. TESTING DEDICATED Q&A AGENT (RAG RETRIEVAL)")
    print("==================================================")
    question = "Explain Multi-Agent Collaboration paradigms and orchestrator engines."
    print(f"User Question: '{question}'")

    qa_res = qa_agent.answer_question(user_id=user_id, question=question)
    print("\nQ&A Agent Response:")
    print(f"  - Can Answer: {qa_res['can_answer']}")
    print(f"  - Confidence Score: {qa_res['confidence_score']:.4f}")
    print(f"  - Chunks Used: {qa_res['chunks_used']}")
    print(f"  - Citations Count: {len(qa_res['sources'])}")
    print("\nAnswer Snippet:")
    print("--------------------------------------------------")
    print(qa_res["answer"][:400] + "...")
    print("--------------------------------------------------")

    assert qa_res["can_answer"] is True, "Q&A Agent should be able to answer from persistent ChromaDB memory!"
    assert len(qa_res["sources"]) > 0, "Citations should be present!"

    print("\n🎉 ALL PIPELINE INTEGRATION TESTS PASSED PERFECTLY!")

if __name__ == "__main__":
    run_test()
