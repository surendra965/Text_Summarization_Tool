
# summarize/summarizer.py
from __future__ import annotations
from typing import List, Tuple
import re

# ---- Sumy summarizers ----
from sumy.parsers.plaintext import PlaintextParser
from sumy.nlp.tokenizers import Tokenizer
from sumy.summarizers.lsa import LsaSummarizer
from sumy.summarizers.luhn import LuhnSummarizer
from sumy.summarizers.lex_rank import LexRankSummarizer
from sumy.summarizers.text_rank import TextRankSummarizer

# ---- For URL/article extraction ----
import requests
from bs4 import BeautifulSoup
from readability import Document

# ---- For file parsing ----
from docx import Document as DocxDocument
from pypdf import PdfReader


ALGORITHMS = {
    "lsa": LsaSummarizer,
    "luhn": LuhnSummarizer,
    "lexrank": LexRankSummarizer,
    "textrank": TextRankSummarizer,
}

def _clean_text(text: str) -> str:
    # Basic cleanup: collapse excessive whitespace
    text = re.sub(r"\s+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()

def summarize_text(text: str, sentences: int = 5, language: str = "english", algorithm: str = "lsa") -> List[str]:
    """Summarize plain text into N sentences using chosen algorithm."""
    if not text or not text.strip():
        return []
    sentences = max(1, min(int(sentences), 20))
    SummarizerClass = ALGORITHMS.get(algorithm.lower(), LsaSummarizer)

    parser = PlaintextParser.from_string(_clean_text(text), Tokenizer(language))
    summarizer = SummarizerClass()
    summary = summarizer(parser.document, sentences)
    return [str(s) for s in summary]

def chunk_text(text: str, chunk_size: int = 4000, overlap: int = 300) -> List[str]:
    """Split very long text into overlapping chunks for more stable summaries."""
    text = _clean_text(text)
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        if end == len(text): break
        start = end - overlap
    return chunks

def summarize_long_text(text: str, target_sentences: int = 10, algorithm: str = "lsa") -> List[str]:
    """
    For very long inputs:
      1) summarize each chunk lightly,
      2) join chunk-summaries,
      3) summarize again to final length.
    """
    pieces = chunk_text(text)
    if len(pieces) == 1:
        return summarize_text(pieces[0], sentences=target_sentences, algorithm=algorithm)

    interim_summaries = []
    for p in pieces:
        interim = summarize_text(p, sentences=max(3, target_sentences // 2), algorithm=algorithm)
        interim_summaries.append(" ".join(interim))

    mega_text = " ".join(interim_summaries)
    return summarize_text(mega_text, sentences=target_sentences, algorithm=algorithm)

# -------------------- URL / Article extraction --------------------

class ExtractionError(Exception): pass

def extract_text_from_url(url: str, timeout: int = 15) -> str:
    """
    Fetches a web page, uses Readability to pull main article, falls back to <body> text.
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        }
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        html = resp.text

        doc = Document(html)
        content_html = doc.summary()
        soup = BeautifulSoup(content_html, "html.parser")
        text = soup.get_text(separator="\n")

        if not text or len(text.strip()) < 200:
            # fallback: whole page body
            soup_full = BeautifulSoup(html, "html.parser")
            body = soup_full.find("body")
            text = body.get_text(separator="\n") if body else soup_full.get_text(separator="\n")

        text = _clean_text(text)
        if len(text) < 100:
            raise ExtractionError("Page content too short to summarize.")
        return text
    except Exception as e:
        raise ExtractionError(f"Failed to extract article: {e}")

# -------------------- File parsing --------------------

def extract_text_from_file(django_file) -> Tuple[str, str]:
    """
    Returns (text, ext). Supports .txt, .pdf, .docx
    """
    name = (getattr(django_file, "name", "") or "").lower()
    if name.endswith(".txt"):
        raw = django_file.read()
        try:
            text = raw.decode("utf-8")
        except Exception:
            text = raw.decode("latin-1", errors="ignore")
        return _clean_text(text), "txt"

    if name.endswith(".pdf"):
        reader = PdfReader(django_file)
        pages = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
        text = "\n".join(pages)
        return _clean_text(text), "pdf"

    if name.endswith(".docx"):
        doc = DocxDocument(django_file)
        text = "\n".join(p.text for p in doc.paragraphs)
        return _clean_text(text), "docx"

    raise ExtractionError("Unsupported file type. Please upload .txt, .pdf, or .docx")
