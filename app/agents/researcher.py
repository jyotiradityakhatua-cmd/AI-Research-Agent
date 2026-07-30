import logging
from typing import List, Dict, Any
from app.tools.search_tool import search_tool
from app.tools.web_scraper import web_scraper

logger = logging.getLogger(__name__)

class ResearchAgent:
    def execute_research(self, search_queries: List[str]) -> List[Dict[str, Any]]:
        logger.info(f"Executing web research across {len(search_queries)} queries...")
        collected_sources = []
        seen_urls = set()

        for query in search_queries:
            search_results = search_tool.search(query, max_results=3)
            for res in search_results:
                url = res.get("url")
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)

                # Attempt web scraping
                scraped = web_scraper.scrape_url(url)
                if scraped.get("success") and scraped.get("content"):
                    collected_sources.append({
                        "title": res.get("title", scraped.get("title", "Web Source")),
                        "url": url,
                        "content": scraped.get("content"),
                        "snippet": res.get("snippet", ""),
                        "source": "Web Search & Scraping"
                    })
                else:
                    # Fallback to search snippet
                    collected_sources.append({
                        "title": res.get("title", "Web Result"),
                        "url": url,
                        "content": res.get("snippet", ""),
                        "snippet": res.get("snippet", ""),
                        "source": "Web Search Snippet"
                    })

        logger.info(f"Collected {len(collected_sources)} unique research sources.")
        return collected_sources

researcher_agent = ResearchAgent()
