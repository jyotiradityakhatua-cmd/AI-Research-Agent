import logging
import uuid
from typing import Dict, Any
from langgraph.graph import StateGraph, END
from app.config import settings
from app.graph.state import ResearchState
from app.agents.planner import planner_agent
from app.agents.researcher import researcher_agent
from app.agents.writer import writer_agent
from app.rag.retriever import rag_retriever
from app.rag.ingest import ingestion_pipeline
from app.utils.pdf_generator import pdf_generator
from app.database.metadata_db import metadata_db

logger = logging.getLogger(__name__)

# Node functions
def planner_node(state: ResearchState) -> Dict[str, Any]:
    logger.info("Executing Planner Node...")
    
    # 1. First check if ChromaDB already has answers (Smart Retrieval)
    chunks, meets_thresh, score = rag_retriever.retrieve(
        user_id=state.user_id,
        query=state.topic,
        threshold=settings.SIMILARITY_SCORE_THRESHOLD
    )
    
    plan = planner_agent.plan(state.topic, state.user_id)
    
    need_search = not (state.is_qa_flow and meets_thresh)

    step_info = {"step": "Planner", "need_web_search": need_search, "rag_score": score}
    
    return {
        "planner_notes": plan["planner_notes"],
        "search_queries": plan["search_queries"],
        "need_web_search": need_search,
        "rag_chunks": chunks,
        "steps_log": state.steps_log + [step_info]
    }

def rag_retriever_node(state: ResearchState) -> Dict[str, Any]:
    logger.info("Executing RAG Retriever Node...")
    chunks, _, score = rag_retriever.retrieve(
        user_id=state.user_id,
        query=state.topic,
        threshold=0.3
    )
    step_info = {"step": "RAG Retriever", "chunks_found": len(chunks)}
    return {
        "rag_chunks": chunks,
        "steps_log": state.steps_log + [step_info]
    }

def search_agent_node(state: ResearchState) -> Dict[str, Any]:
    logger.info("Executing Search Agent Node...")
    sources = researcher_agent.execute_research(state.search_queries)
    step_info = {"step": "Search Agent", "sources_collected": len(sources)}
    return {
        "raw_sources": sources,
        "steps_log": state.steps_log + [step_info]
    }

def summarization_node(state: ResearchState) -> Dict[str, Any]:
    logger.info("Executing Summarization Node...")
    step_info = {"step": "Summarization", "summary_ready": True}
    return {
        "steps_log": state.steps_log + [step_info]
    }

def report_generator_node(state: ResearchState) -> Dict[str, Any]:
    logger.info("Executing Report Generator Node...")
    report_res = writer_agent.generate_report(
        topic=state.topic,
        planner_notes=state.planner_notes,
        sources=state.raw_sources,
        rag_chunks=state.rag_chunks
    )
    
    report_id = f"rep_{uuid.uuid4().hex[:10]}"
    md_file_path = settings.REPORTS_DIR / f"{report_id}.md"
    with open(md_file_path, "w", encoding="utf-8") as f:
        f.write(report_res["markdown"])

    step_info = {"step": "Report Generator", "report_id": report_id}
    return {
        "report_title": report_res["title"],
        "markdown_content": report_res["markdown"],
        "markdown_path": str(md_file_path),
        "steps_log": state.steps_log + [step_info]
    }

def pdf_generator_node(state: ResearchState) -> Dict[str, Any]:
    logger.info("Executing PDF Generator Node...")
    report_id = state.markdown_path.split("/")[-1].replace(".md", "") if state.markdown_path else f"rep_{uuid.uuid4().hex[:10]}"
    pdf_file_path = settings.REPORTS_DIR / f"{report_id}.pdf"
    
    pdf_generator.generate_pdf(
        title=state.report_title or state.topic,
        markdown_content=state.markdown_content,
        output_pdf_path=str(pdf_file_path)
    )
    
    step_info = {"step": "PDF Generator", "pdf_path": str(pdf_file_path)}
    return {
        "pdf_path": str(pdf_file_path),
        "steps_log": state.steps_log + [step_info]
    }

def rag_ingestion_node(state: ResearchState) -> Dict[str, Any]:
    logger.info("Executing RAG Ingestion Node...")
    report_id = state.markdown_path.split("/")[-1].replace(".md", "") if state.markdown_path else f"rep_{uuid.uuid4().hex[:10]}"
    
    chunk_count = ingestion_pipeline.ingest_report(
        user_id=state.user_id,
        report_id=report_id,
        topic=state.topic,
        markdown_content=state.markdown_content,
        sources=state.raw_sources
    )

    summary_snippet = state.markdown_content[:300].replace("#", "").strip() + "..."
    metadata_db.save_report(
        report_id=report_id,
        user_id=state.user_id,
        topic=state.topic,
        title=state.report_title or state.topic,
        summary=summary_snippet,
        markdown_path=state.markdown_path,
        pdf_path=state.pdf_path,
        sources=state.raw_sources,
        chunk_count=chunk_count
    )

    step_info = {"step": "RAG Ingestion", "chunks_stored": chunk_count}
    return {
        "chunk_count": chunk_count,
        "steps_log": state.steps_log + [step_info]
    }

# Decision router
def route_planner(state: ResearchState) -> str:
    if state.need_web_search:
        return "search_agent"
    return "rag_retriever"

def build_research_graph():
    builder = StateGraph(ResearchState)

    builder.add_node("planner", planner_node)
    builder.add_node("search_agent", search_agent_node)
    builder.add_node("rag_retriever", rag_retriever_node)
    builder.add_node("summarization", summarization_node)
    builder.add_node("report_generator", report_generator_node)
    builder.add_node("pdf_generator", pdf_generator_node)
    builder.add_node("rag_ingestion", rag_ingestion_node)

    builder.set_entry_point("planner")

    builder.add_conditional_edges(
        "planner",
        route_planner,
        {
            "search_agent": "search_agent",
            "rag_retriever": "rag_retriever"
        }
    )

    builder.add_edge("search_agent", "summarization")
    builder.add_edge("rag_retriever", "summarization")
    builder.add_edge("summarization", "report_generator")
    builder.add_edge("report_generator", "pdf_generator")
    builder.add_edge("pdf_generator", "rag_ingestion")
    builder.add_edge("rag_ingestion", END)

    return builder.compile()

research_graph = build_research_graph()
