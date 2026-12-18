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
uvicorn api:app --reload --port 8000
```

Terminal 2:

```powershell
npm install
npm run dev
```

Open the Vite URL printed by npm. Set `VITE_API_BASE_URL` in `.env` to the API server address for local development, and restart Vite after changing it.

## Live deployment

- **Frontend:** [https://ai-powered-youtube-summarizer.netlify.app/](https://ai-powered-youtube-summarizer.netlify.app/)
- **Backend API:** [https://content-summarizer-api.onrender.com](https://content-summarizer-api.onrender.com)
- **Health check:** [https://content-summarizer-api.onrender.com/health](https://content-summarizer-api.onrender.com/health)

The backend health check has been verified and returns `{"status":"ok"}`. Its CORS response allows the Netlify origin `https://ai-powered-youtube-summarizer.netlify.app`. The root `netlify.toml` now supplies `VITE_API_BASE_URL=https://content-summarizer-api.onrender.com` to Netlify builds. A new production build and deploy is required for the frontend bundle to use this value. The frontend URL currently returns a `401 Login Redirect`, so public access and browser-based summarization remain unverified.
## Environment variables

| Variable | Used by | Description |
| --- | --- | --- |
| `GROQ_API_KEY` | Python backend and Streamlit | Secret Groq credential; required for summaries |
| `GROQ_MODEL` | Python backend | Optional Groq model override; defaults to `openai/gpt-oss-120b` |
| `CORS_ORIGINS` | FastAPI | Comma-separated allowed frontend origins; set to the exact Netlify site origin in production |
| `VITE_API_BASE_URL` | Vite frontend | Backend base URL, e.g. `https://your-api.onrender.com`; never put secrets here |

## How summarization works

### YouTube

The API validates and extracts the 11-character video ID from supported YouTube URL forms, retrieves English captions, and passes transcript text to Groq. Long input is split into bounded pieces, summarized, then combined into a final response with main topics, important points, insights, and takeaways. Videos with no English captions cannot be summarized. Render/cloud IP addresses may be blocked by YouTube; the API reports that separately and does not retry blocked requests. It retries network timeouts and explicit server-side 5xx responses at most twice with short delays.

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

The site is [ai-powered-youtube-summarizer.netlify.app](https://ai-powered-youtube-summarizer.netlify.app/). Netlify currently requires a team login to access it. In Netlify, open **Project configuration → General → Visitor access → Project visibility** and make the production project public (also disable any separate access gate if configured).

The included `netlify.toml` sets build command `npm run build`, publish directory `dist`, Node.js 22, and SPA fallback routing. The root `netlify.toml` declares `VITE_API_BASE_URL=https://content-summarizer-api.onrender.com` under `[build.environment]`, avoiding a dashboard environment-variable entry. Pushes to the connected Git branch should trigger a new production build; otherwise trigger one from Netlify. Vite embeds the configured value in the frontend bundle during the build. Never configure `GROQ_API_KEY` in Netlify.
## Deploy the backend to Render

The deployed API is [https://content-summarizer-api.onrender.com](https://content-summarizer-api.onrender.com), with health check [https://content-summarizer-api.onrender.com/health](https://content-summarizer-api.onrender.com/health). The health check currently returns `{"status":"ok"}`. The existing `render.yaml` defines the free Python web service, `uvicorn api:app --host 0.0.0.0 --port $PORT`, and `/health` health check. Render Free services may sleep after inactivity and have an ephemeral filesystem; see [Render free instance limits](https://render.com/docs/free).

The Render environment must keep `GROQ_API_KEY` as a secret value and set `CORS_ORIGINS` to `https://ai-powered-youtube-summarizer.netlify.app`. A request with that origin was verified to receive the matching `Access-Control-Allow-Origin` response.
## Troubleshooting and known limitations

- **Missing or rejected key:** Set a valid `GROQ_API_KEY` in `.env` locally or as a Render secret. Do not paste it into frontend configuration.
- **Groq rate limit or network error:** Wait and retry; free/developer limits depend on the account and selected model.
- **No captions:** The selected video must have English captions accessible to the transcript service. The deployed Render service can be blocked because YouTube restricts requests from cloud-provider IP ranges. The app reports `RequestBlocked`/`IpBlocked` without retrying or bypassing the restriction. Restoring transcript access may require deploying from an IP/provider YouTube permits; a package update alone cannot change the Render egress IP.
- **CORS error:** The browser origin must exactly match an entry in backend `CORS_ORIGINS`, including scheme and hostname.
- **Frontend cannot connect:** Confirm `VITE_API_BASE_URL` is the deployed backend origin and rebuild/redeploy after changing it.
- **First backend request is slow:** Render Free sleeps after 15 idle minutes and waking can take about a minute.
- **PDF has no text:** Image scans need OCR; encrypted PDFs and files over 15 MB are not accepted.
- **Free hosting:** Netlify Free currently includes 300 monthly credits with a hard cap; production deploys use credits, and projects pause if the account exhausts its allowance. Render Free services can sleep/restart and are not intended for production-critical workloads. These quotas and eligibility may change, so verify [Netlify's credit limits](https://docs.netlify.com/manage/billing/billing-for-credit-based-plans/credit-based-pricing-plans/) and Render terms before a public demonstration.

## Security

Never commit `.env`, publish a Groq key in frontend variables, or share logs containing secrets. The browser sends content to the selected backend, and summaries are generated by the Groq service configured on that backend.
