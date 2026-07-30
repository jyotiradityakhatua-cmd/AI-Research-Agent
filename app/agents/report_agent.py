import uuid
import logging
from typing import Dict, Any, Callable, Optional
from app.config import settings
from app.agents.planner import planner_agent
from app.agents.researcher import researcher_agent
from app.agents.writer import writer_agent
from app.utils.pdf_generator import pdf_generator
from app.rag.ingest import ingestion_pipeline
from app.database.metadata_db import metadata_db

logger = logging.getLogger(__name__)

class FullResearchOrchestrator:
    def run_research_pipeline(
        self,
        topic: str,
        user_id: str = "default_user",
        progress_callback: Optional[Callable[[str, int], None]] = None
    ) -> Dict[str, Any]:
        """
        Runs the complete end-to-end research flow:
        Plan -> Web Search -> Extract -> Summarize/Write Report -> PDF -> ChromaDB Ingestion
        """
        report_id = f"rep_{uuid.uuid4().hex[:10]}"
        logger.info(f"Starting pipeline {report_id} for topic '{topic}'")

        def notify(stage: str, percent: int):
            if progress_callback:
                progress_callback(stage, percent)

        # 1. Planning Stage
        notify("Formulating Research Plan & Search Queries...", 15)
        plan_data = planner_agent.plan(topic, user_id)
        
        # 2. Web Research & Gathering
        notify("Executing Web Searches & Extracting Source Content...", 35)
        sources = researcher_agent.execute_research(plan_data["search_queries"])

        # 3. Report Synthesis (Markdown)
        notify("Synthesizing Markdown Research Report...", 60)
        report_res = writer_agent.generate_report(
            topic=topic,
            planner_notes=plan_data["planner_notes"],
            sources=sources
        )
        markdown_content = report_res["markdown"]
        title = report_res["title"]

        # Save Markdown file
        md_filename = f"{report_id}.md"
        md_file_path = settings.REPORTS_DIR / md_filename
        with open(md_file_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)

        # 4. PDF Generation
        notify("Compiling Styled Technical PDF Report...", 80)
        pdf_filename = f"{report_id}.pdf"
        pdf_file_path = settings.REPORTS_DIR / pdf_filename
        pdf_generator.generate_pdf(
            title=title,
            markdown_content=markdown_content,
            output_pdf_path=str(pdf_file_path)
        )

        # 5. ChromaDB RAG Ingestion Pipeline
        notify("Ingesting Report & Source Chunks into ChromaDB Knowledge Base...", 95)
        chunk_count = ingestion_pipeline.ingest_report(
            user_id=user_id,
            report_id=report_id,
            topic=topic,
            markdown_content=markdown_content,
            sources=sources
        )

        # 6. Metadata Database Save
        summary_snippet = markdown_content[:300].replace("#", "").strip() + "..."
        metadata_db.save_report(
            report_id=report_id,
            user_id=user_id,
            topic=topic,
            title=title,
            summary=summary_snippet,
            markdown_path=str(md_file_path),
            pdf_path=str(pdf_file_path),
            sources=sources,
            chunk_count=chunk_count
        )

        notify("Research Trajectory & Ingestion Complete!", 100)

        return {
            "report_id": report_id,
            "user_id": user_id,
            "topic": topic,
            "title": title,
            "markdown_path": str(md_file_path),
            "pdf_path": str(pdf_file_path),
            "markdown_content": markdown_content,
            "chunk_count": chunk_count,
            "sources_count": len(sources)
        }

full_research_orchestrator = FullResearchOrchestrator()
