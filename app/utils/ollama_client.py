import logging
import httpx
from typing import Dict, Any, List, Optional
from app.config import settings

logger = logging.getLogger(__name__)

class OllamaClient:
    def __init__(self, base_url: str = settings.OLLAMA_BASE_URL, model: str = settings.OLLAMA_MODEL_NAME):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.3) -> str:
        """
        Calls Ollama generate API endpoint for model qwen2.5:14b.
        """
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature
            }
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            logger.info(f"Sending prompt to Ollama model {self.model} at {url}...")
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    response_text = data.get("response", "")
                    if response_text.strip():
                        return response_text.strip()
                else:
                    logger.warning(f"Ollama request returned status code {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.warning(f"Failed to communicate with Ollama server ({url}) for model {self.model}: {e}")

        return ""

ollama_client = OllamaClient()
