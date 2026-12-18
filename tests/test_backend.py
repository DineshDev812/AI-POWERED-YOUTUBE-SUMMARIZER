import unittest
import os
from types import SimpleNamespace
from unittest.mock import patch

from backend import SummarizerError, VideoSummarizer, parse_youtube_url, extract_transcript


class VideoUrlTests(unittest.TestCase):
    def test_supported_youtube_url_forms(self):
        video_id = "dQw4w9WgXcQ"
        for url in (
            f"https://www.youtube.com/watch?v={video_id}",
            f"https://youtu.be/{video_id}?si=abc",
            f"https://youtube.com/shorts/{video_id}",
            f"https://www.youtube.com/embed/{video_id}",
            f"https://youtube.com/live/{video_id}",
        ):
            with self.subTest(url=url):
                self.assertEqual(parse_youtube_url(url), video_id)

    def test_rejects_malformed_and_non_youtube_urls(self):
        for url in ("", "https://example.com/watch?v=dQw4w9WgXcQ", "https://youtu.be/short"):
            with self.subTest(url=url), self.assertRaises(SummarizerError):
                parse_youtube_url(url)

    def test_transcript_text_is_flattened(self):
        item = type("Caption", (), {"text": "hello"})()
        fetched = type("Transcript", (), {"__iter__": lambda self: iter([item, item])})()
        with patch("backend.YouTubeTranscriptApi") as api:
            api.return_value.fetch.return_value = fetched
            text, video_id = extract_transcript("https://youtu.be/dQw4w9WgXcQ")
        self.assertEqual((text, video_id), ("hello hello", "dQw4w9WgXcQ"))


class ChunkingTests(unittest.TestCase):
    def test_empty_content_is_rejected(self):
        with self.assertRaisesRegex(SummarizerError, "no readable text"):
            VideoSummarizer._chunks("  ")

    def test_long_content_is_split_at_boundaries(self):
        chunks = VideoSummarizer._chunks("word " * 6000)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 14_000 for chunk in chunks))

    @patch.dict(os.environ, {"GROQ_API_KEY": ""})
    @patch("backend.Groq")
    def test_missing_key_fails_without_constructing_client(self, groq):
        with self.assertRaisesRegex(SummarizerError, "GROQ_API_KEY"):
            VideoSummarizer()
        groq.assert_not_called()

    def test_successful_ai_response_is_returned(self):
        service = object.__new__(VideoSummarizer)
        service.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
            create=lambda **_kwargs: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="A real summary"))])
        )))
        self.assertEqual(service.generate_summary("A transcript."), "A real summary")

    def test_long_transcript_is_summarized_in_stages(self):
        service = object.__new__(VideoSummarizer)
        calls = []

        def fake_summary(text, instructions=None):
            calls.append((text, instructions))
            return "Section summary."

        service._summarize_chunk = fake_summary
        result = service.generate_summary("word " * 6000)
        self.assertEqual(result, "Section summary.")
        self.assertGreater(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
