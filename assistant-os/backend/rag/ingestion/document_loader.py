"""
rag/ingestion/document_loader.py
=================================
Loads raw text from PDF, TXT, and CSV files.

HOW DOCUMENT LOADING WORKS:
  Each file type needs a different parser:
    - TXT: just read the file as plain text
    - PDF: use PyMuPDF (fitz) to extract text page by page
    - CSV: use pandas to read rows and convert to readable text

  The output is always the same structure:
    {
      "text": "full extracted text...",
      "metadata": {
        "filename": "report.pdf",
        "file_type": "pdf",
        "page_count": 12,
        "char_count": 45000,
        "file_path": "/path/to/file"
      }
    }

  This uniform output means the chunker doesn't care what file type it got.

WHY PYMUPDF (fitz):
  - Fastest Python PDF library
  - Handles complex layouts, tables, multi-column text
  - Extracts text with page numbers (useful for citations)
  - Handles encrypted PDFs (with password)

DEBUGGING COMMON ISSUES:
  - PDF returns empty text: PDF may be image-based (scanned). Needs OCR (future phase).
  - CSV encoding error: Try encoding="latin-1" or "cp1252" instead of "utf-8"
  - Large file slow: Normal. 100-page PDF may take 2-3 seconds to parse.
"""

import csv
import io
from pathlib import Path
from typing import Dict, Any, Optional

from debug.logger import console_log


class DocumentLoader:
    """
    Loads documents from disk and extracts their text content.

    SUPPORTED FORMATS:
      .txt  → plain text
      .pdf  → PDF via PyMuPDF
      .csv  → CSV via pandas, converted to readable text
      .md   → Markdown (treated as plain text)
    """

    SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".csv", ".md"}

    def load(self, file_path: str | Path) -> Dict[str, Any]:
        """
        Load a document and return its text + metadata.

        Args:
            file_path: Path to the document file

        Returns:
            {
              "text": str,           # Full extracted text
              "metadata": {
                "filename": str,
                "file_type": str,
                "char_count": int,
                "file_path": str,
                "page_count": int,   # PDF only
                "row_count": int,    # CSV only
              }
            }

        Raises:
            ValueError: If file type is not supported
            FileNotFoundError: If file doesn't exist
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = path.suffix.lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type: {ext}. "
                f"Supported: {', '.join(self.SUPPORTED_EXTENSIONS)}"
            )

        console_log.info(f"Loading document: {path.name} ({ext})")

        if ext == ".pdf":
            return self._load_pdf(path)
        elif ext == ".csv":
            return self._load_csv(path)
        else:
            # .txt and .md
            return self._load_text(path)

    def load_from_bytes(
        self,
        content: bytes,
        filename: str,
    ) -> Dict[str, Any]:
        """
        Load a document from raw bytes (used when receiving uploaded files via API).

        Args:
            content: Raw file bytes
            filename: Original filename (used to determine file type)

        Returns:
            Same structure as load()
        """
        ext = Path(filename).suffix.lower()

        if ext not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {ext}")

        console_log.info(f"Loading document from bytes: {filename} ({len(content)} bytes)")

        if ext == ".pdf":
            return self._load_pdf_bytes(content, filename)
        elif ext == ".csv":
            return self._load_csv_bytes(content, filename)
        else:
            return self._load_text_bytes(content, filename)

    # ─────────────────────────────────────────────
    # Private loaders
    # ─────────────────────────────────────────────

    def _load_text(self, path: Path) -> Dict[str, Any]:
        """Load a plain text or markdown file."""
        # Try UTF-8 first, fall back to latin-1 for Windows files
        for encoding in ["utf-8", "latin-1", "cp1252"]:
            try:
                text = path.read_text(encoding=encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            # If all encodings fail, read with error replacement
            text = path.read_text(encoding="utf-8", errors="replace")

        return {
            "text": text,
            "metadata": {
                "filename": path.name,
                "file_type": path.suffix.lstrip("."),
                "char_count": len(text),
                "file_path": str(path),
            },
        }

    def _load_text_bytes(self, content: bytes, filename: str) -> Dict[str, Any]:
        """Load text from bytes."""
        for encoding in ["utf-8", "latin-1", "cp1252"]:
            try:
                text = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            text = content.decode("utf-8", errors="replace")

        return {
            "text": text,
            "metadata": {
                "filename": filename,
                "file_type": Path(filename).suffix.lstrip("."),
                "char_count": len(text),
                "file_path": filename,
            },
        }

    def _load_pdf(self, path: Path) -> Dict[str, Any]:
        """
        Load a PDF file using PyMuPDF.

        WHAT PYMUPDF DOES:
          Opens the PDF, iterates through each page,
          extracts text with layout preservation.
          Page breaks are marked with "\n\n--- Page N ---\n\n"
          so the chunker can use them as natural split points.
        """
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError(
                "PyMuPDF not installed. Run: pip install PyMuPDF"
            )

        doc = fitz.open(str(path))
        pages_text = []

        for page_num, page in enumerate(doc, start=1):
            # get_text("text") extracts plain text
            # get_text("blocks") would give positioned blocks (for layout analysis)
            page_text = page.get_text("text").strip()
            if page_text:
                pages_text.append(f"--- Page {page_num} ---\n{page_text}")

        doc.close()

        full_text = "\n\n".join(pages_text)

        return {
            "text": full_text,
            "metadata": {
                "filename": path.name,
                "file_type": "pdf",
                "char_count": len(full_text),
                "file_path": str(path),
                "page_count": len(pages_text),
            },
        }

    def _load_pdf_bytes(self, content: bytes, filename: str) -> Dict[str, Any]:
        """Load PDF from bytes (for uploaded files)."""
        try:
            import fitz
        except ImportError:
            raise ImportError("PyMuPDF not installed. Run: pip install PyMuPDF")

        # fitz.open() can open from bytes using stream parameter
        doc = fitz.open(stream=content, filetype="pdf")
        pages_text = []

        for page_num, page in enumerate(doc, start=1):
            page_text = page.get_text("text").strip()
            if page_text:
                pages_text.append(f"--- Page {page_num} ---\n{page_text}")

        doc.close()
        full_text = "\n\n".join(pages_text)

        return {
            "text": full_text,
            "metadata": {
                "filename": filename,
                "file_type": "pdf",
                "char_count": len(full_text),
                "file_path": filename,
                "page_count": len(pages_text),
            },
        }

    def _load_csv(self, path: Path) -> Dict[str, Any]:
        """
        Load a CSV file and convert to readable text.

        WHY CONVERT CSV TO TEXT:
          The LLM understands natural language, not raw CSV.
          We convert each row to "Column: Value, Column: Value" format.
          This makes the data readable and searchable.

        EXAMPLE:
          CSV row: name,age,city → "name: Alice, age: 30, city: NYC"
        """
        rows = []
        try:
            with open(path, "r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader):
                    # Convert row dict to readable string
                    row_text = ", ".join(f"{k}: {v}" for k, v in row.items() if v)
                    rows.append(f"Row {i+1}: {row_text}")
        except UnicodeDecodeError:
            with open(path, "r", encoding="latin-1", newline="") as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader):
                    row_text = ", ".join(f"{k}: {v}" for k, v in row.items() if v)
                    rows.append(f"Row {i+1}: {row_text}")

        full_text = "\n".join(rows)

        return {
            "text": full_text,
            "metadata": {
                "filename": path.name,
                "file_type": "csv",
                "char_count": len(full_text),
                "file_path": str(path),
                "row_count": len(rows),
            },
        }

    def _load_csv_bytes(self, content: bytes, filename: str) -> Dict[str, Any]:
        """Load CSV from bytes."""
        for encoding in ["utf-8", "latin-1"]:
            try:
                text_content = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            text_content = content.decode("utf-8", errors="replace")

        rows = []
        reader = csv.DictReader(io.StringIO(text_content))
        for i, row in enumerate(reader):
            row_text = ", ".join(f"{k}: {v}" for k, v in row.items() if v)
            rows.append(f"Row {i+1}: {row_text}")

        full_text = "\n".join(rows)

        return {
            "text": full_text,
            "metadata": {
                "filename": filename,
                "file_type": "csv",
                "char_count": len(full_text),
                "file_path": filename,
                "row_count": len(rows),
            },
        }


# Singleton
document_loader = DocumentLoader()
