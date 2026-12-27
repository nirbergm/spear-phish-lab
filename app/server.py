"""
FastAPI server — receives and records tracking events.

Endpoints the phishing email points to:
  GET /p/{token}.gif  -> returns a 1x1 transparent pixel and logs an 'open' event
  GET /t/{token}      -> shows a fake landing page and logs a 'click' event
"""
import base64

from fastapi import FastAPI, Request
from fastapi.responses import Response, HTMLResponse

from app import db

app = FastAPI(title="Spear-Phish Lab")

# Create the database tables as soon as the app starts.
db.init_db()

# A 1x1 transparent GIF (43 bytes) — the classic invisible tracking pixel.
_PIXEL_GIF = base64.b64decode(
    "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
)


@app.get("/p/{token}.gif")
def tracking_pixel(token: str, request: Request) -> Response:
    """Logs that the email was opened, then returns the invisible pixel."""
    db.log_event(
        token,
        "open",
        ip=request.client.host,
        user_agent=request.headers.get("user-agent"),
    )
    return Response(content=_PIXEL_GIF, media_type="image/gif")


@app.get("/t/{token}", response_class=HTMLResponse)
def landing(token: str, request: Request) -> str:
    """Logs that the link was clicked, then shows a fake landing page."""
    db.log_event(
        token,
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
