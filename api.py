"""FastAPI service used by the Netlify frontend."""

import io
import os
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from PyPDF2 import PdfReader

from backend import SummarizerError, VideoSummarizer, extract_transcript

app = FastAPI(title="Content Summarizer API", version="1.0.0")
origins = [item.strip() for item in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if item.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
MAX_PDF_BYTES = 15 * 1024 * 1024


class YouTubeRequest(BaseModel):
    url: str


def summarizer():
    try:
        return VideoSummarizer()
    except SummarizerError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/youtube")
def summarize_youtube(payload: YouTubeRequest):
    try:
        transcript, video_id = extract_transcript(payload.url)
        summary = summarizer().generate_summary(transcript)
        return {"summary": summary, "video_id": video_id, "thumbnail_url": f"https://img.youtube.com/vi/{video_id}/maxresdefault.jpg"}
    except SummarizerError as exc:
        message = str(exc)
        status = 400 if "valid YouTube" in message or "captions" in message or "unavailable" in message else 503
        raise HTTPException(status_code=status, detail=message) from None


@app.post("/api/pdf")
def summarize_pdf(file: UploadFile = File(...)):
    if file.content_type != "application/pdf" and not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Upload a PDF file.")
    data = file.file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF is too large. Maximum size is 15 MB.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="This file is not a readable PDF.")
    try:
        reader = PdfReader(io.BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
        page_count = len(reader.pages)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="The PDF is corrupted or could not be read.") from None
    if not text:
        raise HTTPException(status_code=400, detail="No selectable text was found. Scanned PDFs need OCR and are not supported yet.")
    try:
        summary = summarizer().generate_summary(text)
    except SummarizerError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    return {"summary": summary, "filename": file.filename, "pages": page_count}
