import logging
from pathlib import Path
from typing import Dict, Any
import pypdf

logger = logging.getLogger(__name__)

class PDFExtractorTool:
    def extract_text(self, file_path: str) -> Dict[str, Any]:
        path = Path(file_path)
        if not path.exists():
            return {"filename": path.name, "text": "", "pages": 0, "success": False, "error": "File not found"}

        try:
            reader = pypdf.PdfReader(str(path))
            pages_text = []
            for i, page in enumerate(reader.pages):
                txt = page.extract_text() or ""
                if txt.strip():
                    pages_text.append(f"--- Page {i+1} ---\n{txt}")

            full_text = "\n\n".join(pages_text)
            return {
                "filename": path.name,
                "text": full_text,
                "pages": len(reader.pages),
                "success": True
            }
        except Exception as e:
            logger.error(f"Error extracting PDF {path.name}: {e}")
            return {"filename": path.name, "text": "", "pages": 0, "success": False, "error": str(e)}

pdf_extractor = PDFExtractorTool()
