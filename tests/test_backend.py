import unittest
import os
from types import SimpleNamespace
from unittest.mock import patch
from requests.exceptions import HTTPError, Timeout
from youtube_transcript_api._errors import IpBlocked, NoTranscriptFound, TranscriptsDisabled, VideoUnavailable, YouTubeRequestFailed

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

    def test_ip_block_is_not_retried(self):
        with patch("backend.YouTubeTranscriptApi") as api, patch("backend.time.sleep") as sleep:
            api.return_value.fetch.side_effect = IpBlocked("dQw4w9WgXcQ")
            with self.assertRaisesRegex(SummarizerError, "blocking transcript requests"):
                extract_transcript("https://youtu.be/dQw4w9WgXcQ")
        api.return_value.fetch.assert_called_once()
        sleep.assert_not_called()

    def test_missing_captions_are_reported_separately(self):
        cases = (
            (TranscriptsDisabled("dQw4w9WgXcQ"), "disabled"),
            (NoTranscriptFound("dQw4w9WgXcQ", ["en"], []), "No English captions"),
        )
        for exception, message in cases:
            with self.subTest(exception=type(exception).__name__), patch("backend.YouTubeTranscriptApi") as api:
                api.return_value.fetch.side_effect = exception
                with self.assertRaisesRegex(SummarizerError, message):
                    extract_transcript("https://youtu.be/dQw4w9WgXcQ")
                api.return_value.fetch.assert_called_once()

    def test_unavailable_video_is_reported_separately(self):
        with patch("backend.YouTubeTranscriptApi") as api:
            api.return_value.fetch.side_effect = VideoUnavailable("dQw4w9WgXcQ")
            with self.assertRaisesRegex(SummarizerError, "video is unavailable"):
                extract_transcript("https://youtu.be/dQw4w9WgXcQ")

    def test_network_timeout_retries_then_succeeds(self):
        item = type("Caption", (), {"text": "hello"})()
        fetched = type("Transcript", (), {"__iter__": lambda self: iter([item])})()
        with patch("backend.YouTubeTranscriptApi") as api, patch("backend.time.sleep") as sleep:
            api.return_value.fetch.side_effect = [Timeout("temporary"), fetched]
            text, video_id = extract_transcript("https://youtu.be/dQw4w9WgXcQ")
        self.assertEqual((text, video_id), ("hello", "dQw4w9WgXcQ"))
        self.assertEqual(api.return_value.fetch.call_count, 2)
        sleep.assert_called_once_with(0.5)

    def test_server_error_retries_but_rate_limit_does_not(self):
        item = type("Caption", (), {"text": "hello"})()
        fetched = type("Transcript", (), {"__iter__": lambda self: iter([item])})()
        unavailable = YouTubeRequestFailed("dQw4w9WgXcQ", HTTPError("503 Server Error"))
        with patch("backend.YouTubeTranscriptApi") as api, patch("backend.time.sleep") as sleep:
            api.return_value.fetch.side_effect = [unavailable, fetched]
            extract_transcript("https://youtu.be/dQw4w9WgXcQ")
        self.assertEqual(api.return_value.fetch.call_count, 2)
        sleep.assert_called_once_with(0.5)

        limited = YouTubeRequestFailed("dQw4w9WgXcQ", HTTPError("429 Too Many Requests"))
        with patch("backend.YouTubeTranscriptApi") as api, patch("backend.time.sleep") as sleep:
            api.return_value.fetch.side_effect = limited
            with self.assertRaisesRegex(SummarizerError, "rate-limiting"):
                extract_transcript("https://youtu.be/dQw4w9WgXcQ")
        api.return_value.fetch.assert_called_once()
        sleep.assert_not_called()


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
