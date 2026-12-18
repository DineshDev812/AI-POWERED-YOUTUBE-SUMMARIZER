"""Shared transcript and Groq summarization services."""

import os
import re
import time
from urllib.parse import urlparse, parse_qs

from dotenv import load_dotenv
from groq import Groq
from groq import APIConnectionError, APITimeoutError, AuthenticationError, RateLimitError
from requests.exceptions import ConnectionError as RequestsConnectionError, Timeout as RequestsTimeout
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    CouldNotRetrieveTranscript,
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    YouTubeRequestFailed,
    VideoUnavailable,
    VideoUnplayable,
)

load_dotenv()

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
CHUNK_CHARS = 14_000
TRANSCRIPT_MAX_ATTEMPTS = 3
TRANSCRIPT_RETRY_DELAYS = (0.5, 1.5)
SUMMARY_INSTRUCTIONS = (
    "Create a useful, accurate summary with clear headings for Main topics, "
    "Important points, Key insights, and Final takeaways. Do not invent facts. "
    "Keep the final summary concise and easy to scan."
)


class SummarizerError(Exception):
    """An actionable error safe to show to an application user."""


def parse_youtube_url(url: str) -> str:
    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").lower()
        video_id = None
        if host in {"youtu.be", "www.youtu.be"}:
            video_id = parsed.path.strip("/").split("/")[0]
        elif host == "youtube.com" or host.endswith(".youtube.com"):
            if parsed.path == "/watch":
                video_id = parse_qs(parsed.query).get("v", [None])[0]
            else:
                parts = parsed.path.strip("/").split("/")
                if len(parts) > 1 and parts[0] in {"shorts", "embed", "live", "v"}:
                    video_id = parts[1]
        if video_id and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            return video_id
    except (ValueError, AttributeError):
        pass
    raise SummarizerError("Enter a valid YouTube video URL.")


def extract_transcript(url: str):
    video_id = parse_youtube_url(url)
    for attempt in range(TRANSCRIPT_MAX_ATTEMPTS):
        try:
            fetched = YouTubeTranscriptApi().fetch(video_id, languages=["en", "en-US", "en-GB"])
            text = " ".join(item.text for item in fetched if item.text).strip()
            if not text:
                raise SummarizerError("This video has captions, but the transcript is empty.")
            return text, video_id
        except SummarizerError:
            raise
        except (IpBlocked, RequestBlocked):
            # Repeating from the same Render egress address will not clear an IP block.
            raise SummarizerError("YouTube is blocking transcript requests from this server's IP address. Try again later or use a different deployment region/provider.") from None
        except TranscriptsDisabled:
            raise SummarizerError("Captions are disabled for this video.") from None
        except NoTranscriptFound:
            raise SummarizerError("No English captions are available for this video.") from None
        except (VideoUnavailable, VideoUnplayable):
            raise SummarizerError("This video is unavailable or cannot be accessed.") from None
        except YouTubeRequestFailed as exc:
            # The library wraps HTTP failures as text; retry only explicit transient 5xx responses.
            status_match = re.search(r"\b(\d{3})\b", getattr(exc, "reason", ""))
            status = int(status_match.group(1)) if status_match else None
            if (status == 408 or (status is not None and status >= 500)) and attempt < TRANSCRIPT_MAX_ATTEMPTS - 1:
                time.sleep(TRANSCRIPT_RETRY_DELAYS[attempt])
                continue
            if status == 429:
                raise SummarizerError("YouTube is rate-limiting transcript requests. Please wait before trying again.") from None
            if status == 408 or (status is not None and status >= 500):
                raise SummarizerError("YouTube's transcript service is temporarily unavailable. Please try again later.") from None
            raise SummarizerError("YouTube could not provide this transcript. It may be disabled or unavailable.") from None
        except (RequestsConnectionError, RequestsTimeout, TimeoutError):
            if attempt < TRANSCRIPT_MAX_ATTEMPTS - 1:
                time.sleep(TRANSCRIPT_RETRY_DELAYS[attempt])
                continue
            raise SummarizerError("A network error prevented transcript retrieval. Please try again later.") from None
        except CouldNotRetrieveTranscript:
            raise SummarizerError("YouTube could not provide this transcript. It may be disabled or unavailable.") from None
        except Exception:
            # Do not expose request internals, cookies, or provider details to callers.
            raise SummarizerError("An unexpected error prevented transcript retrieval. Please try again later.") from None


class VideoSummarizer:
    def __init__(self, api_key=None):
        api_key = api_key or os.getenv("GROQ_API_KEY")
        if not api_key:
            raise SummarizerError("Groq API key is missing. Set GROQ_API_KEY in your environment.")
        self.client = Groq(api_key=api_key, timeout=90.0, max_retries=2)

    def extract_transcript(self, yt_url):
        return extract_transcript(yt_url)

    def _summarize_chunk(self, text, instructions=SUMMARY_INSTRUCTIONS):
        try:
            result = self.client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": text},
                ],
                temperature=0.2,
                max_tokens=1800,
            )
            answer = result.choices[0].message.content if result.choices else None
            if not answer or not answer.strip():
                raise SummarizerError("The AI service returned an empty summary. Please try again.")
            return answer.strip()
        except SummarizerError:
            raise
        except AuthenticationError:
            raise SummarizerError("Groq rejected the API key. Check GROQ_API_KEY.") from None
        except RateLimitError:
            raise SummarizerError("Groq rate limit reached. Please wait a moment and try again.") from None
        except (APIConnectionError, APITimeoutError, TimeoutError):
            raise SummarizerError("Could not reach Groq in time. Please try again.") from None
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            if status == 401:
                raise SummarizerError("Groq rejected the API key. Check GROQ_API_KEY.") from None
            if status == 429:
                raise SummarizerError("Groq rate limit reached. Please wait a moment and try again.") from None
            raise SummarizerError("Groq could not generate a summary. Check your model configuration and try again.") from None

    @staticmethod
    def _chunks(text):
        text = text.strip()
        if not text:
            raise SummarizerError("There is no readable text to summarize.")
        chunks = []
        while len(text) > CHUNK_CHARS:
            split = text.rfind(" ", 0, CHUNK_CHARS)
            if split < CHUNK_CHARS // 2:
                split = CHUNK_CHARS
            chunks.append(text[:split])
            text = text[split:].lstrip()
        if text:
            chunks.append(text)
        return chunks

    def generate_summary(self, transcript_text):
        chunks = self._chunks(transcript_text)
        if len(chunks) == 1:
            return self._summarize_chunk(chunks[0])
        partials = [self._summarize_chunk(chunk, "Summarize this section faithfully, retaining key facts and insights.") for chunk in chunks]
        combined = "\n\n".join(partials)
        # Hierarchical reduction also handles very long documents with many chunks.
        while len(combined) > CHUNK_CHARS:
            combined = "\n\n".join(
                self._summarize_chunk(chunk, "Combine these section summaries without losing important details.")
                for chunk in self._chunks(combined)
            )
        return self._summarize_chunk(combined)
