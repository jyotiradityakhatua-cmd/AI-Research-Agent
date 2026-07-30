from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class ResearchState(BaseModel):
    user_id: str = "default_user"
    topic: str = ""
    is_qa_flow: bool = False
    planner_notes: str = ""
    search_queries: List[str] = Field(default_factory=list)
    need_web_search: bool = True
    rag_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    raw_sources: List[Dict[str, Any]] = Field(default_factory=list)
    report_title: str = ""
    markdown_content: str = ""
    markdown_path: str = ""
    pdf_path: str = ""
    chunk_count: int = 0
    steps_log: List[Dict[str, Any]] = Field(default_factory=list)
    final_answer: str = ""
