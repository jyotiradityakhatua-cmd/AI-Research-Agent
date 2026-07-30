import logging
import httpx
from bs4 import BeautifulSoup
from typing import Dict, Any

logger = logging.getLogger(__name__)

class WebScraperTool:
    def scrape_url(self, url: str, timeout: float = 8.0) -> Dict[str, Any]:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        }
        try:
            with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
                response = client.get(url)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, "html.parser")
                    
                    # Remove scripts, styles, navs
                    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "svg"]):
                        tag.decompose()

                    title = soup.title.string.strip() if soup.title and soup.title.string else url
                    text = soup.get_text(separator="\n")
                    
                    # Clean up blank lines
                    lines = [line.strip() for line in text.splitlines() if line.strip()]
                    clean_text = "\n".join(lines)
                    
                    return {
                        "url": url,
                        "title": title,
                        "content": clean_text[:6000],  # cap length for LLM processing
                        "success": True
                    }
        except Exception as e:
            logger.warning(f"Failed to scrape {url}: {e}")

        return {
            "url": url,
            "title": url,
            "content": "",
            "success": False
        }

web_scraper = WebScraperTool()
