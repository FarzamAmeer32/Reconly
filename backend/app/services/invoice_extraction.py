"""Read text from invoice PDFs and ask Grok to organize the fields."""

from typing import Protocol

import fitz
from xai_sdk import Client
from xai_sdk.chat import system, user

from app.core.config import settings
from app.schemas.invoice import InvoiceExtraction


MAX_PDF_PAGES = 20


class InvoiceExtractor(Protocol):
    def extract(self, document_text: str) -> InvoiceExtraction: ...


def read_pdf_text(pdf_bytes: bytes) -> str:
    """Read selectable text first and use Tesseract only on image-only pages."""

    pages: list[str] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
        if pdf.page_count == 0 or pdf.page_count > MAX_PDF_PAGES:
            raise ValueError(f"PDF must have between 1 and {MAX_PDF_PAGES} pages.")

        for page in pdf:
            text = page.get_text("text").strip()
            # OCR takes much longer than normal text reading, so use it only when needed.
            if len(text) < 40:
                text_page = page.get_textpage_ocr(language="eng", dpi=200, full=True)
                text = page.get_text("text", textpage=text_page).strip()
            pages.append(text)

    combined = "\n\n".join(pages).strip()
    if not combined:
        raise ValueError("No readable text was found in this PDF.")
    return combined


class GrokInvoiceExtractor:
    """Use xAI's official SDK to return invoice fields in a checked shape."""

    def __init__(self) -> None:
        if settings.xai_api_key is None or not settings.xai_api_key.get_secret_value().strip():
            raise RuntimeError("The Grok API key is not configured.")
        # The SDK timeout prevents an API request from waiting forever.
        self.client = Client(
            api_key=settings.xai_api_key.get_secret_value(),
            timeout=settings.xai_timeout_seconds,
        )

    def extract(self, document_text: str) -> InvoiceExtraction:
        chat = self.client.chat.create(
            model=settings.xai_model,
            messages=[
                system(
                    "Extract facts from invoice text. Never guess missing values. "
                    "Use ISO currency codes. Keep line descriptions as written. "
                    "Put unclear or conflicting fields in review_notes."
                ),
                user(document_text),
            ],
        )
        _response, invoice = chat.parse(InvoiceExtraction)
        return invoice
