"""
FastAPI server — receives and records tracking events.

Endpoints the phishing email points to:
  GET /p/{token}.gif  -> returns a 1x1 transparent pixel and logs an 'open' event
  GET /t/{token}      -> shows a fake landing page and logs a 'click' event
"""
import base64
import re

from fastapi import FastAPI, Request, Form
from fastapi.responses import Response, HTMLResponse, RedirectResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app import db, mailer
from app.ai_engine import SAMPLE_PROFILES, generate_email

app = FastAPI(title="Spear-Phish Lab")

# Create the database tables as soon as the app starts.
db.init_db()

# Jinja2 loads and renders the HTML files in the templates/ folder.
# autoescape makes Jinja2 escape HTML inside injected values (XSS protection).
jinja_env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html"]),
)

# Tokens are 12 lowercase hex characters (see ai_engine.generate_email).
_TOKEN_RE = re.compile(r"[0-9a-f]+")


def _clean_token(raw: str) -> str:
    """Keeps only the leading hex part of a token.

    A mail client may fold a trailing character from the email text into the
    clicked link (e.g. '/t/<token>.'). Stripping it here means the event is
    still logged against the correct target.
    """
    match = _TOKEN_RE.match(raw.lower())
    return match.group(0) if match else raw


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    """The campaign dashboard: summary stats + a table of every target.

    Load the template, render it with the query results (Jinja2 fills the
    {{ }} and {% %} placeholders), and return the finished HTML page.
    """
    template = jinja_env.get_template("dashboard.html")
    return template.render(
        summary=db.get_summary(),
        targets=db.get_targets_with_stats(),
        profiles=SAMPLE_PROFILES,
    )


@app.post("/run")
def run_campaign(profile_index: int = Form(...), to_addr: str = Form(...)):
    """Generate a phishing email for the chosen profile, record it, and send it.

    POST (not GET) because this changes state -- it sends an email. We then
    redirect to '/' (the Post/Redirect/Get pattern) so refreshing the page does
    not resend the email.
    """
    profile = SAMPLE_PROFILES[profile_index]
    email = generate_email(profile)
    db.add_target(
        email["token"], profile.full_name, profile.role,
        profile.company, to_addr, email["subject"],
    )
    mailer.send_email(to_addr, email["subject"], email["body"], token=email["token"])
    return RedirectResponse(url="/", status_code=303)


@app.get("/api/state")
def api_state() -> dict:
    """Returns the current campaign state as JSON.

    The dashboard polls this endpoint to refresh the summary and the targets
    table on its own, so the page never has to reload the whole document.
    """
    return {"summary": db.get_summary(), "targets": db.get_targets_with_stats()}

# A 1x1 transparent GIF (43 bytes) — the classic invisible tracking pixel.
_PIXEL_GIF = base64.b64decode(
    "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
)


@app.get("/p/{token}.gif")
def tracking_pixel(token: str, request: Request) -> Response:
    """Logs that the email was opened, then returns the invisible pixel."""
    db.log_event(
        _clean_token(token),
        "open",
        ip=request.client.host,
        user_agent=request.headers.get("user-agent"),
    )
    return Response(content=_PIXEL_GIF, media_type="image/gif")


@app.get("/t/{token}", response_class=HTMLResponse)
def landing(token: str, request: Request) -> str:
    """Logs that the link was clicked, then shows a fake landing page."""
    db.log_event(
        _clean_token(token),
        "click",
        ip=request.client.host,
        user_agent=request.headers.get("user-agent"),
    )
    return """
    <html>
      <head><title>Session expired</title></head>
      <body style="font-family: sans-serif; text-align: center; margin-top: 12%;">
        <h1>Your session has expired</h1>
        <p>For your security, please sign in again to continue.</p>
      </body>
    </html>
    """
