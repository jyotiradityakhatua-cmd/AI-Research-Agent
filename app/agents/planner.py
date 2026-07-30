import re
import json
import logging
from typing import List, Dict, Any, Optional
from app.config import settings
from app.utils.ollama_client import ollama_client

logger = logging.getLogger(__name__)

class PlannerAgent:
    def plan(self, topic: str, user_id: str) -> Dict[str, Any]:
        """
        Creates an execution plan for a given research topic using Ollama qwen2.5:14b.
        Generates targeted web search queries.
        """
        logger.info(f"Planner Agent generating strategy for '{topic}' using Ollama model '{settings.OLLAMA_MODEL_NAME}' (user: {user_id})")
        
        clean_topic = topic.strip()
        
        # Try Ollama query formulation
        ollama_plan = self._plan_with_ollama(clean_topic)
        if ollama_plan and ollama_plan.get("search_queries"):
            ollama_plan["user_id"] = user_id
            return ollama_plan

        # Default fallback queries
        search_queries = [
            f"{clean_topic} overview architecture best practices",
            f"{clean_topic} latest research papers and implementation guide",
            f"{clean_topic} multi agent orchestration state of the art",
            f"{clean_topic} practical case studies benchmark performance"
        ]

        planner_notes = (
            f"Objective: Create a production-grade research report on '{clean_topic}' using Ollama {settings.OLLAMA_MODEL_NAME}.\n"
            f"Workflow Sections:\n"
            f"1. Executive Summary\n"
            f"2. Intro\n"
            f"3. Methodology\n"
            f"4. Finding\n"
            f"5. Comparison\n"
            f"6. Advantages\n"
            f"7. Limitations\n"
            f"8. Future Scope\n"
            f"9. Web Search Results\n"
            f"10. Conclusion\n"
            f"11. References"
        )

        return {
            "topic": clean_topic,
            "user_id": user_id,
            "planner_notes": planner_notes,
            "search_queries": search_queries
        }

    def _plan_with_ollama(self, topic: str) -> Optional[Dict[str, Any]]:
        prompt = f"""
System: You are an expert research planner. Output ONLY raw valid JSON. Do not write any conversational text or markdown wrap.

Task: Formulate a research plan and 4 web search queries for topic: "{topic}".

JSON Schema:
{{
  "planner_notes": "Detailed research strategy notes...",
  "search_queries": [
    "query 1",
    "query 2",
    "query 3",
    "query 4"
  ]
}}
"""
        response_text = ollama_client.generate(prompt=prompt, temperature=0.1)
        if not response_text:
            return None

        # Clean markdown code blocks if present
        cleaned_text = response_text
        if "```json" in cleaned_text:
            cleaned_text = cleaned_text.split("```json")[1].split("```")[0].strip()
        elif "```" in cleaned_text:
            cleaned_text = cleaned_text.split("```")[1].split("```")[0].strip()

        # Regex fallback to extract JSON object between first { and last }
        json_match = re.search(r'\{.*\}', cleaned_text, re.DOTALL)
        if json_match:
            cleaned_text = json_match.group(0)

        try:
            parsed = json.loads(cleaned_text)
            if isinstance(parsed, dict):
                queries = parsed.get("search_queries", [])
                # Ensure queries is a list of strings
                if isinstance(queries, list) and len(queries) > 0:
                    clean_queries = [str(q).strip() for q in queries if str(q).strip()]
                    return {
                        "topic": topic,
                        "user_id": "default",
                        "planner_notes": str(parsed.get("planner_notes", f"Research strategy for {topic}")),
                        "search_queries": clean_queries
                    }
        except Exception as e:
            logger.warning(f"Could not parse Ollama planning JSON output: {e}. Raw response: {response_text[:200]}")

        return None

planner_agent = PlannerAgent()
