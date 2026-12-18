import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from api import app
from backend import SummarizerError


class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

    @patch("api.summarizer")
    @patch("api.extract_transcript", return_value=("captions", "dQw4w9WgXcQ"))
    def test_youtube_returns_summary_and_thumbnail(self, _transcript, make_summarizer):
        make_summarizer.return_value.generate_summary.return_value = "Main topics\nA summary"
        response = self.client.post("/api/youtube", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["summary"], "Main topics\nA summary")
        self.assertIn("dQw4w9WgXcQ", response.json()["thumbnail_url"])

    @patch("api.extract_transcript", side_effect=SummarizerError("Enter a valid YouTube video URL."))
    def test_invalid_youtube_url_returns_clear_error(self, _transcript):
        response = self.client.post("/api/youtube", json={"url": "https://example.com"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("valid YouTube", response.json()["detail"])

    def test_pdf_rejects_non_pdf_upload(self):
        response = self.client.post("/api/pdf", files={"file": ("bad.pdf", b"not a pdf", "application/pdf")})
        self.assertEqual(response.status_code, 400)

    @patch("api.summarizer", side_effect=SummarizerError("Groq API key is missing."))
    @patch("api.PdfReader")
    def test_pdf_reports_missing_groq_key(self, reader, _make_summarizer):
        page = type("Page", (), {"extract_text": lambda self: "readable text"})()
        reader.return_value.is_encrypted = False
        reader.return_value.pages = [page]
        response = self.client.post("/api/pdf", files={"file": ("sample.pdf", b"%PDF-1.4 fake", "application/pdf")})
        self.assertEqual(response.status_code, 503)
        self.assertIn("key is missing", response.json()["detail"])

    @patch("api.PdfReader")
    def test_pdf_with_no_extractable_text_is_rejected(self, reader):
        page = type("Page", (), {"extract_text": lambda self: ""})()
        reader.return_value.is_encrypted = False
        reader.return_value.pages = [page]
        response = self.client.post("/api/pdf", files={"file": ("scan.pdf", b"%PDF-1.4 fake", "application/pdf")})
        self.assertEqual(response.status_code, 400)
        self.assertIn("No selectable text", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
