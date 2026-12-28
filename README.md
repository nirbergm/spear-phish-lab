# Spear-Phish Lab

I built this as a network-security course project: a fully local, isolated platform
that simulates an AI-generated spear-phishing campaign from end to end. The goal is to
understand — in a controlled environment — how a modern phishing email is generated,
delivered, and measured, and why these techniques work, so they can be recognized and
defended against.

> ⚠️ **Authorized educational use only.**
> This is a self-contained lab. It runs entirely on `localhost`, uses a local mail
> catcher ([Mailpit](https://github.com/axllent/mailpit)) that **never delivers mail to
> the real internet**, and operates only on **fictional dummy target profiles**. It is
> intended for security education and awareness. Do not use it to target real people.

---

## How it works

```
  Dashboard  ──(1) pick target──►  Python engine (FastAPI)
  (browser)                              │
      ▲                                  │ (2) prompt
      │ (6) live stats                   ▼
      │                           Ollama (local LLM)
      │                                  │ (3) email text
      │                                  ▼
      │                           smtplib → Mailpit (SMTP :1025)
      │                                  │ (4) mail received
      │                                  ▼
      └────────────── SQLite ◄──(5) tracking pixel + landing-page click
                     (open / click events)
```

1. The operator selects a target profile in the dashboard and clicks **Run campaign**.
2. The engine builds a prompt and asks a **local** LLM (via Ollama) for a tailored email.
3. The model returns a structured subject + body; a unique tracking token is injected.
4. The email is sent through `smtplib` to Mailpit, where it appears in a web inbox.
5. When the email is **opened**, a 1×1 tracking pixel loads from our server → an `open`
   event is logged. When the **link is clicked**, a fake landing page is shown → a
   `click` event is logged. Both carry the token, IP, and user-agent.
6. The dashboard shows live per-target statistics and auto-refreshes every 5 seconds.

---

## Tech stack

| Area | Technology |
|------|------------|
| Language | Python 3.13 |
| Web server | FastAPI + Uvicorn |
| Templates | Jinja2 |
| Database | SQLite (standard-library `sqlite3`) |
| Email | `smtplib` + `EmailMessage` → Mailpit |
| LLM | Ollama running `llama3.2:1b` (CPU-friendly) |
| Config | `python-dotenv` (`.env` file) |

---

## Project structure

```
spear-phish-lab/
├── app/
│   ├── config.py       # Loads settings from .env (one source of truth)
│   ├── ai_engine.py    # Prompt + Ollama call + tracking-link injection
│   ├── db.py           # SQLite layer: targets, events, stat queries
│   ├── mailer.py       # Builds multipart email with tracking pixel, sends to Mailpit
│   └── server.py       # FastAPI app: dashboard, run endpoint, pixel + landing routes
├── templates/
│   └── dashboard.html  # Jinja2 dashboard (Bootstrap)
├── data/               # SQLite database file lives here (git-ignored)
├── docs/
│   └── learning-log.md # Living design/learning notes
├── requirements.txt
└── .env.example        # Copy to .env
```

---

## Prerequisites

- **Python 3.13+**
- **Docker** (to run Mailpit)
- **[Ollama](https://ollama.com/)** installed locally

---

## Setup

All commands below are for **Windows PowerShell** from the project root. On macOS/Linux,
replace the venv activation line with `source .venv/bin/activate`.

### 1. Create a virtual environment and install dependencies

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Create your config file

```powershell
Copy-Item .env.example .env
```

The defaults in `.env.example` already match a standard local setup; adjust only if your
ports differ.

### 3. Start Mailpit (local mail catcher)

```powershell
docker run -d --name phishlab-mailpit -p 1025:1025 -p 8025:8025 axllent/mailpit
```

- SMTP endpoint: `localhost:1025` (the app sends here)
- Web inbox: http://localhost:8025 (you read mail here)

### 4. Start Ollama and pull the model

```powershell
ollama pull llama3.2:1b
```

Ollama serves its API on `http://localhost:11434` by default.

---

## Running the app

```powershell
.venv\Scripts\python.exe -m uvicorn app.server:app --port 8000 --reload
```

Then open:

- **Dashboard:** http://localhost:8000
- **Mailpit inbox:** http://localhost:8025

---

## Usage

1. Open the **dashboard** at http://localhost:8000.
2. In the **Run campaign** form, pick a target profile and a recipient address, then
   click **Run campaign**. (The first generation may take a few seconds while the model
   loads into memory.)
3. The email is generated and delivered to Mailpit. Open the **Mailpit inbox** and view it.
4. **Opening** the email loads the tracking pixel → the dashboard records an `open`.
   **Clicking** the link opens the fake landing page → it records a `click`.
5. The dashboard **auto-refreshes every 5 seconds**, showing totals, open/click rates,
   and per-target status with timestamps.

### Command-line helpers (optional)

```powershell
# Initialize the database (also runnable on its own)
.venv\Scripts\python.exe -m app.db

# Run a full campaign for the first sample profile without the UI
.venv\Scripts\python.exe -m app.mailer
```

---

## How tracking works (short version)

A mail client renders HTML by fetching every image it references. The email embeds an
invisible 1×1 image whose URL contains a unique token:

```
http://127.0.0.1:8000/p/<token>.gif
```

Requesting that image reaches our server, which logs an `open` for that token — this is
the classic **tracking pixel**. The in-email link (`/t/<token>`) works the same way for
clicks. This is exactly why real mail clients **block remote images by default**, which
is itself a defense worth understanding.

---

## Project status

- ✅ Environment & local LLM engine
- ✅ AI email generation (structured output, English)
- ✅ Tracking server + SQLite (pixel open / landing click)
- ✅ Management dashboard (live stats, run campaigns)
- ⏳ Submission & live demo

See [`docs/learning-log.md`](docs/learning-log.md) for the full design rationale and
debugging notes.
