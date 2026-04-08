# AI Technical Interviewer

A full-stack AI interview practice app with a Python API backend and a React frontend.

## Stack

- Python + FastAPI
- React + Vite
- SQLite
- OpenAI-compatible LLM API

## File Structure

```text
AI Technical Interviewer/
|-- app.py
|-- auth.py
|-- evaluator.py
|-- question_gen.py
|-- requirements.txt
|-- .env.example
|-- README.md
|-- frontend/
|   |-- package.json
|   |-- vite.config.js
|   |-- index.html
|   |-- src/
|       |-- App.jsx
|       |-- index.css
|       |-- main.jsx
|-- database/
|   |-- __init__.py
|   |-- db.py
|-- utils/
|   |-- __init__.py
|   |-- prompts.py
```

## Features

- Secure signup and login with salted password hashing
- React UI with polished dark and light themes
- Five-question interview flow with AI generation and AI evaluation
- Final report with strengths, weaknesses, and verdict
- SQLite-backed interview history and persistent login sessions
- Demo mode fallback when LLM credentials are missing

## Run Locally

1. Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

2. Install Python dependencies:

```powershell
pip install -r requirements.txt
```

3. Install frontend dependencies and build the React app:

```powershell
cd frontend
npm install
npm run build
cd ..
```

4. Optional: create `.env` from the example for live LLM responses:

```powershell
Copy-Item .env.example .env
```

- `LLM_API_KEY`: your API key
- `LLM_BASE_URL`: your OpenAI-compatible API base URL
- `LLM_MODEL`: the model name to use

5. Start the full app:

```powershell
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

6. Open:

```text
http://127.0.0.1:8000
```

## Frontend Development Mode

If you want hot reload while editing the React UI:

```powershell
cd frontend
npm run dev
```

Then run the FastAPI backend separately on port `8000`. The Vite dev server proxies `/api` requests to the backend automatically.

## Notes

- The SQLite database is stored at `database/interviewer.db`.
- Session tokens are stored in SQLite and reused by the React frontend with `localStorage`.
- If the LLM is not configured, the app still works in demo mode with mock questions and evaluations.
