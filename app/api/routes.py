import os
import json
import uuid
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.graph.workflow import research_graph
from app.graph.state import ResearchState
from app.agents.qa_agent import qa_agent
from app.agents.report_agent import full_research_orchestrator
from app.rag.ingest import ingestion_pipeline
from app.rag.chroma_store import chroma_store
from app.tools.pdf_extractor import pdf_extractor
from app.database.metadata_db import metadata_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

# Request / Response Schemas
class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str

class LoginRequest(BaseModel):
    username_or_email: str
    password: str

class ResearchRequest(BaseModel):
    topic: str
    user_id: str = "user_101"

class QARequest(BaseModel):
    question: str
    user_id: str = "user_101"

@router.post("/auth/register")
async def register(req: RegisterRequest):
    if not req.username.strip() or not req.email.strip() or not req.password.strip():
        raise HTTPException(status_code=400, detail="All fields are required")

    try:
        user = metadata_db.register_user(
            username=req.username.strip(),
            email=req.email.strip(),
            password=req.password.strip()
        )
        return {"status": "success", "user": user}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Error registering user: {e}")
        raise HTTPException(status_code=500, detail="Registration failed")

@router.post("/auth/login")
async def login(req: LoginRequest):
    if not req.username_or_email.strip() or not req.password.strip():
        raise HTTPException(status_code=400, detail="Username/email and password required")

    user = metadata_db.authenticate_user(
        username_or_email=req.username_or_email.strip(),
        password=req.password.strip()
    )
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username/email or password")

    return {"status": "success", "user": user}

@router.post("/research")
async def start_research(req: ResearchRequest):
    if not req.topic.strip():
        raise HTTPException(status_code=400, detail="Topic cannot be empty")

    try:
        res = full_research_orchestrator.run_research_pipeline(
            topic=req.topic.strip(),
            user_id=req.user_id.strip()
        )
        return {
            "status": "success",
            "report_id": res["report_id"],
            "title": res["title"],
            "markdown_content": res["markdown_content"],
            "chunk_count": res["chunk_count"],
            "sources_count": res["sources_count"],
            "pdf_url": f"/api/reports/{res['report_id']}/pdf"
        }
    except Exception as e:
        logger.error(f"Error in research trajectory: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/research/stream")
async def stream_research(topic: str, user_id: str = "user_101"):
    """
    Streams SSE progress updates for long-running research tasks.
    """
    async def event_generator():
        queue = []

        def on_progress(stage: str, percent: int):
            data = json.dumps({"stage": stage, "percent": percent})
            queue.append(data)

        # Run pipeline in separate thread or step generator
        import threading
        result_holder = {}

        def run_target():
            try:
                res = full_research_orchestrator.run_research_pipeline(
                    topic=topic,
                    user_id=user_id,
                    progress_callback=on_progress
                )
                result_holder["res"] = res
            except Exception as ex:
                result_holder["error"] = str(ex)

        t = threading.Thread(target=run_target)
        t.start()

        import asyncio
        while t.is_alive() or queue:
            while queue:
                msg = queue.pop(0)
                yield f"data: {msg}\n\n"
            await asyncio.sleep(0.3)

        if "error" in result_holder:
            err_msg = json.dumps({"stage": f"Error: {result_holder['error']}", "percent": -1, "error": True})
            yield f"data: {err_msg}\n\n"
        elif "res" in result_holder:
            res = result_holder["res"]
            complete_msg = json.dumps({
                "stage": "Complete",
                "percent": 100,
                "report_id": res["report_id"],
                "title": res["title"],
                "markdown_content": res["markdown_content"],
                "chunk_count": res["chunk_count"],
                "pdf_url": f"/api/reports/{res['report_id']}/pdf"
            })
            yield f"data: {complete_msg}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/qa")
async def ask_question(req: QARequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    res = qa_agent.answer_question(
        user_id=req.user_id.strip(),
        question=req.question.strip()
    )
    return res

@router.get("/reports")
async def list_reports(user_id: Optional[str] = None):
    reports = metadata_db.get_reports(user_id=user_id)
    return {"reports": reports, "count": len(reports)}

@router.get("/reports/{report_id}")
async def get_report(report_id: str):
    rep = metadata_db.get_report_by_id(report_id)
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # Read Markdown content if available
    md_content = ""
    if rep.get("markdown_path") and os.path.exists(rep["markdown_path"]):
        with open(rep["markdown_path"], "r", encoding="utf-8") as f:
            md_content = f.read()

    rep["markdown_content"] = md_content
    return rep

@router.get("/reports/{report_id}/pdf")
async def download_pdf(report_id: str):
    rep = metadata_db.get_report_by_id(report_id)
    if not rep or not rep.get("pdf_path") or not os.path.exists(rep["pdf_path"]):
        raise HTTPException(status_code=404, detail="PDF report not found")

    filename = f"{rep.get('topic', 'research_report')}.pdf".replace(" ", "_")
    return FileResponse(
        path=rep["pdf_path"],
        media_type="application/pdf",
        filename=filename
    )

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Form("user_101")
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    doc_id = f"doc_{uuid.uuid4().hex[:10]}"
    file_ext = file.filename.split(".")[-1].lower()
    save_path = settings.UPLOADS_DIR / f"{doc_id}_{file.filename}"

    with open(save_path, "wb") as f:
        content = await file.read()
        f.write(content)

    # Extract text content
    if file_ext == "pdf":
        extracted = pdf_extractor.extract_text(str(save_path))
        text_content = extracted.get("text", "")
    else:
        text_content = content.decode("utf-8", errors="ignore")

    if not text_content.strip():
        raise HTTPException(status_code=400, detail="Could not extract readable text from document")

    # Ingest into ChromaDB
    added_chunks = ingestion_pipeline.ingest_text_document(
        user_id=user_id,
        doc_id=doc_id,
        filename=file.filename,
        text_content=text_content,
        file_type=file_ext
    )

    return {
        "status": "success",
        "doc_id": doc_id,
        "filename": file.filename,
        "chunks_added": added_chunks
    }

@router.get("/kb/stats")
async def get_kb_stats(user_id: str = "user_101"):
    stats = chroma_store.get_stats(user_id)
    docs = metadata_db.get_documents(user_id)
    reports = metadata_db.get_reports(user_id)
    return {
        "user_id": user_id,
        "total_chunks": stats["total_chunks"],
        "total_reports": len(reports),
        "total_documents": len(docs),
        "reports": reports,
        "documents": docs
    }
