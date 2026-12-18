# AI-Powered YouTube and PDF Summarizer

A Streamlit application and Netlify-compatible web app for generating structured summaries of captioned YouTube videos and text-based PDF documents. Summary requests are processed by a Python API; Groq credentials remain on the server.

## Overview and features

- Supports YouTube watch, `youtu.be`, Shorts, embed, and live video links.
- Retrieves available English captions with `youtube-transcript-api`.
- Summarizes long transcripts and documents in chunks before combining the results.
- Accepts PDFs up to 15 MB; extracts readable page text and reports encrypted, damaged, scanned, or empty documents clearly.
- Keeps summaries available while switching between YouTube and PDF modes and supports copying the generated text.
- Includes the original Streamlit UI and a visually matched responsive React/Vite frontend for static hosting.
- Keeps Groq API calls, transcript retrieval, and PDF processing in the backend.

## Screenshots

### YouTube summarizer

![Clarity YouTube summarizer dashboard](screenshots/youtube-dashboard.png)

### PDF summarizer

![Clarity PDF summarizer dashboard](screenshots/pdf-dashboard.png)

## Technology stack

Python 3.12, Streamlit, FastAPI, Uvicorn, Groq Python SDK, Groq `openai/gpt-oss-120b`, youtube-transcript-api 1.x, PyPDF2, python-dotenv, React 18, Vite 8, and Netlify.

## Architecture

The Streamlit app uses `backend.py` directly. The browser app is a static React SPA; it calls `api.py` over HTTPS. The API retrieves transcripts or extracts PDF text, invokes the shared Groq summarizer, and returns the summary. The Groq key is configured only on the Python service.

```text
Streamlit app ───────┐
                     ├── backend.py ── Groq API
Netlify React app ── FastAPI api.py ── YouTube transcripts / PDF extraction
```

## Project structure

```text
├── api.py              FastAPI endpoints for the hosted frontend
├── app.py              Original Streamlit interface
├── backend.py          Shared YouTube and Groq summarization logic
├── src/                React frontend
├── index.html          Vite entry page
├── netlify.toml        Netlify build and SPA routing configuration
├── render.yaml         Render backend blueprint
├── requirements.txt    Python dependencies
├── requirements-api.txt API-only deployment dependencies
└── .env.example        Environment variable template
```

## Prerequisites

- Python 3.12 and pip
- Node.js 22.12+ and npm (for the Vite frontend)
- A Groq API key from [Groq Console](https://console.groq.com/)

## Local installation and run

Create a virtual environment and install Python packages:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GROQ_API_KEY` in `.env`. Do not commit this file. Run either the original Streamlit application or the API and browser frontend.

### Original Streamlit app

```powershell
streamlit run app.py
```

### API and React app

Terminal 1:

```powershell
uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2:

```powershell
npm install
npm run dev
```

Open the Vite URL printed by npm (normally `http://localhost:5173`). The default `.env.example` sets `VITE_API_BASE_URL=http://localhost:8000`; Vite reads this value at build/dev startup. Restart Vite after changing it.

## Frontend access

When running the app locally, open [http://localhost:5173](http://localhost:5173) after starting the Vite development server. This is a local development address and works only on the computer running the server. A public frontend URL has not been configured yet; deploy the frontend to Netlify using the instructions below to obtain one.

## Environment variables

| Variable | Used by | Description |
| --- | --- | --- |
| `GROQ_API_KEY` | Python backend and Streamlit | Secret Groq credential; required for summaries |
| `GROQ_MODEL` | Python backend | Optional Groq model override; defaults to `openai/gpt-oss-120b` |
| `CORS_ORIGINS` | FastAPI | Comma-separated allowed frontend origins; set to the exact Netlify site origin in production |
| `VITE_API_BASE_URL` | Vite frontend | Backend base URL, e.g. `https://your-api.onrender.com`; never put secrets here |

## How summarization works

### YouTube

The API validates and extracts the 11-character video ID from supported YouTube URL forms, retrieves English captions, and passes transcript text to Groq. Long input is split into bounded pieces, summarized, then combined into a final response with main topics, important points, insights, and takeaways. Videos with no English captions cannot be summarized.

### PDF

The API checks the file type, size, and PDF signature, extracts text from readable pages, rejects encrypted or empty/scanned PDFs, and summarizes longer text in chunks. Scanned image-only PDFs need OCR, which is not currently included. Uploaded bytes are held in memory for the request and are not intentionally persisted.

## API endpoints

| Method and path | Request | Response |
| --- | --- | --- |
| `GET /health` | None | `{"status":"ok"}` |
| `POST /api/youtube` | JSON `{"url":"https://www.youtube.com/watch?v=..."}` | `summary`, `video_id`, `thumbnail_url` |
| `POST /api/pdf` | Multipart form field `file` (PDF, maximum 15 MB) | `summary`, `filename`, `pages` |

Errors use an HTTP status and a user-readable JSON `detail` message. The API does not return provider credentials or raw exception data.

## Tests and checks

Run syntax checks:

```powershell
python -m compileall app.py api.py backend.py
npm install
npm run build
```

Run the mocked unit tests with `python -m unittest discover -s tests -v`. The app reports absent/invalid Groq credentials and unavailable captions at runtime. Verify live summarization only after configuring a valid Groq key and a working network connection. No live Groq or YouTube request has been confirmed as part of this repository repair.

## Deploy the frontend to Netlify

1. Push this project to a Git repository and import it in Netlify as a Vite site.
2. The included `netlify.toml` sets build command `npm run build`, publish directory `dist`, and SPA fallback routing.
3. In the Netlify site's environment variables, set `VITE_API_BASE_URL` to the deployed backend origin, without a trailing slash (for example `https://your-api.onrender.com`).
4. Trigger a new deploy after setting the variable. Vite embeds this public API base URL at build time; never configure `GROQ_API_KEY` in Netlify.
5. Use the resulting Netlify site origin as the backend's `CORS_ORIGINS` value.

## Deploy the backend to Render

The included `render.yaml` defines a free Python web service, `uvicorn api:app`, and `/health` health check. Render Free services are suitable for demos but sleep after 15 minutes without traffic, can take about a minute to wake, may restart, and have ephemeral filesystems. Render documents a shared 750 free instance-hour monthly allowance; an idle service does not consume active instance hours. Render web service responses can take up to 100 minutes, but this is an outer ceiling rather than a guarantee. Review the current [Render free instance limits](https://render.com/docs/free) before deploying.

1. Connect the repository in Render and create a Blueprint from `render.yaml` (or create a Python web service manually with build command `pip install -r requirements-api.txt` and start command `uvicorn api:app --host 0.0.0.0 --port $PORT`).
2. Set `GROQ_API_KEY` as a secret environment value in Render.
3. Set `CORS_ORIGINS` to your exact Netlify origin, such as `https://your-site.netlify.app`. Add additional origins as a comma-separated list only when needed.
4. Deploy and confirm `https://your-api.onrender.com/health` returns `{"status":"ok"}`.
5. Set the Netlify `VITE_API_BASE_URL` to the Render service origin and redeploy the frontend.

No account access or deployment credentials were available during this code change. There are no live production URLs yet; obtain them from the provider after deployment and replace this note.

## Troubleshooting and known limitations

- **Missing or rejected key:** Set a valid `GROQ_API_KEY` in `.env` locally or as a Render secret. Do not paste it into frontend configuration.
- **Groq rate limit or network error:** Wait and retry; free/developer limits depend on the account and selected model.
- **No captions:** The selected video must have English captions accessible to the transcript service. YouTube can block transcript requests from some hosting IP ranges.
- **CORS error:** The browser origin must exactly match an entry in backend `CORS_ORIGINS`, including scheme and hostname.
- **Frontend cannot connect:** Confirm `VITE_API_BASE_URL` is the deployed backend origin and rebuild/redeploy after changing it.
- **First backend request is slow:** Render Free sleeps after 15 idle minutes and waking can take about a minute.
- **PDF has no text:** Image scans need OCR; encrypted PDFs and files over 15 MB are not accepted.
- **Free hosting:** Netlify Free currently includes 300 monthly credits with a hard cap; production deploys use credits, and projects pause if the account exhausts its allowance. Render Free services can sleep/restart and are not intended for production-critical workloads. These quotas and eligibility may change, so verify [Netlify's credit limits](https://docs.netlify.com/manage/billing/billing-for-credit-based-plans/credit-based-pricing-plans/) and Render terms before a public demonstration.

## Security

Never commit `.env`, publish a Groq key in frontend variables, or share logs containing secrets. The browser sends content to the selected backend, and summaries are generated by the Groq service configured on that backend.


