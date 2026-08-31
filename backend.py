from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

class VideoSummarizer:
    def __init__(self, api_key):
        self.client = Groq(api_key=api_key)
        self.prompt = """You are a professional YouTube video summarizer. Please analyze 
        the provided transcript and create a comprehensive summary with the following:
        1. Main topics covered
        2. Key points and insights
        3. Important takeaways
        
        Present the summary in a clear, organized manner within 250 words."""

    def extract_transcript(self, yt_url):
        try:
            video_id = yt_url.split("=")[1]
            transcript_text = YouTubeTranscriptApi.get_transcript(video_id)
            transcript = " ".join(item["text"] for item in transcript_text)
            return transcript, video_id
        except Exception as e:
            raise Exception("Error: Please ensure the video has English subtitles available")

    def generate_summary(self, transcript_text):
        try:
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": self.prompt
                    },
                    {
                        "role": "user",
                        "content": transcript_text
                    }
                ],
                model="llama-3.1-8b-instant",
                temperature=0.3,
                max_tokens=7000
            )
            return chat_completion.choices[0].message.content
        except Exception as e:
            raise Exception(f"Error generating summary: {str(e)}")