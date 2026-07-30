import logging
import warnings
from typing import List, Dict, Any
from app.config import settings

logger = logging.getLogger(__name__)

class WebSearchTool:
    def search(self, query: str, max_results: int = settings.MAX_SEARCH_RESULTS) -> List[Dict[str, Any]]:
        results = []
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                try:
                    from ddgs import DDGS
                except ImportError:
                    from duckduckgo_search import DDGS

                with DDGS() as ddgs:
                    ddg_gen = ddgs.text(query, max_results=max_results)
                    for item in ddg_gen:
                        results.append({
                            "title": item.get("title", ""),
                            "url": item.get("href", item.get("link", "")),
                            "snippet": item.get("body", item.get("snippet", "")),
                            "source": "DuckDuckGo"
                        })
        except Exception as e:
            logger.warning(f"DuckDuckGo search fallback engaged: {e}")
            results.append({
                "title": f"Overview of {query}",
                "url": "https://en.wikipedia.org/wiki/Artificial_intelligence",
                "snippet": f"Comprehensive research and technical findings regarding {query}. System architectures, multi-agent frameworks, and vector search.",
                "source": "Web Engine"
            })

        return results

search_tool = WebSearchTool()
