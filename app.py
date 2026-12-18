import streamlit as st
from backend import VideoSummarizer, SummarizerError
import PyPDF2
import io
import os
import json
import html
import streamlit.components.v1 as components

from dotenv import load_dotenv
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Content Summarizer",
    page_icon="📚",
    layout="centered"
)
# Custom CSS
st.markdown("""
    <style>
    body {
        background-color: #f8f9fa;
        color: #333;
    }
    .title {
        font-size: 2rem;
        font-weight: bold;
        color: #d90429;
        text-align: center;
        margin-bottom: 1rem;
    }
    .container {
        background: white;
        padding: 2rem;
        border-radius: 12px;
        box-shadow: 0px 4px 12px rgba(0, 0, 0, 0.1);
    }
    .button {
        width: 100%;
        background-color: #d90429;
        color: white;
        font-size: 1rem;
        padding: 0.6rem;
        border-radius: 8px;
    }
    .summary-box {
        background: #f0f2f6;
        padding: 1rem;
        border-radius: 8px;
        font-size: 1rem;
        color: #000;
        margin-top: 1rem;
        white-space: pre-wrap;
    }
    .sidebar .sidebar-content {
        background-color: #ffffff;
    }
    .sidebar-text {
        font-size: 0.9rem;
        color: #666;
    }
    </style>
    """, unsafe_allow_html=True)

# Initialize session state
if 'youtube_summary' not in st.session_state:
    st.session_state.youtube_summary = None
if 'pdf_summary' not in st.session_state:
    st.session_state.pdf_summary = None
if 'active_tab' not in st.session_state:
    st.session_state.active_tab = "YouTube"
if 'youtube_video_id' not in st.session_state:
    st.session_state.youtube_video_id = None

# Sidebar
with st.sidebar:
    st.markdown("<h2 style='text-align: center;'>📑 Navigation</h2>", unsafe_allow_html=True)
    # Store previous tab selection
    previous_tab = st.session_state.active_tab
    # Update current tab selection
    selected_option = st.radio("Choose Summarizer", ["YouTube", "PDF"])
    st.session_state.active_tab = selected_option
    
    st.markdown("---")
    st.markdown("<div class='sidebar-text'>", unsafe_allow_html=True)
    st.markdown("### About")
    st.markdown("This tool helps you summarize:")
    st.markdown("• YouTube videos with subtitles")
    st.markdown("• PDF documents")
    st.markdown("</div>", unsafe_allow_html=True)

# Initialize summarizer
def get_summarizer():
    return VideoSummarizer(api_key=os.getenv("GROQ_API_KEY"))


def copy_button(summary, key):
    # Clipboard access must happen from the user's browser; this small component
    # keeps the existing button label and uses the real generated summary.
    payload = json.dumps(summary).replace("<", "\\u003c")
    button_id = f"copy-{key}"
    components.html(f"""<button id="{button_id}" style="border:0;border-radius:8px;padding:.55rem 1rem;background:#d90429;color:white;cursor:pointer">📋 Copy Summary</button>
    <script>
    const summaryText = {payload};
    const button = document.getElementById("{button_id}");
    button.addEventListener("click", async () => {{
      try {{ await navigator.clipboard.writeText(summaryText); button.textContent = "✅ Copied!";
        setTimeout(() => button.textContent = "📋 Copy Summary", 1800);
      }} catch {{ button.textContent = "Clipboard unavailable"; }}
    }});
    </script>""", height=48)

# Main content
if selected_option == "YouTube":
    st.markdown("<div class='title'>📺 YouTube Video Summarizer</div>", unsafe_allow_html=True)
    
    with st.container():
        with st.form(key='youtube_form'):
            youtube_link = st.text_input("Enter YouTube Video Link:", 
                                       placeholder="Paste the video link here...")
            submit_button = st.form_submit_button("Generate Summary")
    
    if youtube_link and submit_button:
        try:
            with st.spinner("Processing video..."):
                summarizer = get_summarizer()
                transcript, video_id = summarizer.extract_transcript(youtube_link)
                summary = summarizer.generate_summary(transcript)
                st.session_state.youtube_summary = summary
                st.session_state.youtube_video_id = video_id
                
                # Display thumbnail
        except SummarizerError as e:
            st.error(f"❌ {str(e)}")
        except Exception:
            st.error("❌ Something went wrong while processing this video. Please try again.")

    if st.session_state.youtube_video_id:
        st.image(f"https://img.youtube.com/vi/{st.session_state.youtube_video_id}/maxresdefault.jpg", use_container_width=True)
            
    # Display YouTube summary if available
    if st.session_state.youtube_summary:
        st.markdown("### 📝 Summary")
        st.markdown(f"<div class='summary-box'>{html.escape(st.session_state.youtube_summary)}</div>",
                  unsafe_allow_html=True)
        
        copy_button(st.session_state.youtube_summary, "youtube")

else:  # PDF Option
    st.markdown("<div class='title'>📄 PDF Summarizer</div>", unsafe_allow_html=True)
    
    with st.container():
        uploaded_file = st.file_uploader("Upload your PDF", type="pdf")
        if uploaded_file is not None:
            try:
                with st.spinner("Processing PDF..."):
                    # Read PDF content
                    pdf_reader = PyPDF2.PdfReader(io.BytesIO(uploaded_file.getvalue()), strict=True)
                    if pdf_reader.is_encrypted:
                        raise ValueError("Password-protected PDFs are not supported.")
                    text = "\n".join(page.extract_text() or "" for page in pdf_reader.pages).strip()
                    if not text:
                        raise ValueError("No selectable text found. Scanned PDFs need OCR and are not supported yet.")
                    
                    # Generate summary
                    summary = get_summarizer().generate_summary(text)
                    st.session_state.pdf_summary = summary
                    
                    # Display PDF info
                    st.info(f"PDF processed: {uploaded_file.name} ({len(pdf_reader.pages)} pages)")
            except (SummarizerError, ValueError) as e:
                st.error(f"❌ Error processing PDF: {str(e)}")
            except Exception:
                st.error("❌ The PDF is corrupted or could not be read.")
                
    # Display PDF summary if available
    if st.session_state.pdf_summary:
        st.markdown("### 📝 Summary")
        st.markdown(f"<div class='summary-box'>{html.escape(st.session_state.pdf_summary)}</div>",
                  unsafe_allow_html=True)
        
        copy_button(st.session_state.pdf_summary, "pdf")

# Footer
st.markdown("""
    <div style='text-align: center; padding-top: 2rem; color: #666;'>
        
    </div>
    """, unsafe_allow_html=True)
