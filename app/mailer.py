"""
Mailer — sends a generated email to the local Mailpit SMTP server.

Everything stays inside the lab: Mailpit captures the message and shows it in its
web inbox, but never delivers it to the real internet.
"""
import smtplib
from email.message import EmailMessage

from app import config

# A spoofed-looking sender for the simulation (lab only, not a real domain)
DEFAULT_SENDER = "it-security@corp-update.local"


def _to_html(text: str, pixel_url: str = None, link_url: str = None) -> str:
    """Wraps the plain text as minimal HTML (newlines -> <br>).

    If link_url is given, the tracking URL inside the text is turned into a real
    <a> anchor. This makes the click target exact: a mail client can no longer
    fold a trailing '.' from the end of a sentence into the clickable link.

    If a pixel_url is given, appends an invisible 1x1 tracking image. When the
    recipient's mail client renders the HTML it loads that image from our server,
    which logs an 'open' event.
    """
    body_html = text.replace("\n", "<br>\n")
    if link_url:
        body_html = body_html.replace(link_url, f'<a href="{link_url}">{link_url}</a>')
    html = "<html><body>" + body_html
    if pixel_url:
        html += f'\n<img src="{pixel_url}" width="1" height="1" alt="">'
    html += "</body></html>"
    return html


def send_email(to_addr: str, subject: str, body: str,
               token: str = None, sender: str = DEFAULT_SENDER) -> EmailMessage:
    """Builds a multipart email (plain + HTML with tracking pixel) and sends it via Mailpit."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_addr

    # Build the tracking URLs from the token (the pixel and the click link).
    pixel_url = f"{config.BASE_URL}/p/{token}.gif" if token else None
    link_url = f"{config.BASE_URL}/t/{token}" if token else None

    msg.set_content(body)                                                     # the text/plain part
    msg.add_alternative(_to_html(body, pixel_url, link_url), subtype="html")  # the text/html part

    # Connect to Mailpit. No login and no TLS — it is a local lab server.
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as smtp:
        smtp.send_message(msg)

    return msg


# ---------- Manual test run (full campaign): python -m app.mailer ----------
if __name__ == "__main__":
    from app import db
    from app.ai_engine import SAMPLE_PROFILES, generate_email

    db.init_db()
    profile = SAMPLE_PROFILES[0]
    to_addr = "dana.levy@example.com"  # dummy lab recipient

    print(f"Generating an email for {profile.full_name} ...")
    email = generate_email(profile)

    # Record who this email was sent to (links the token to a person).
    db.add_target(email["token"], profile.full_name, profile.role,
                  profile.company, to_addr, email["subject"])

    print(f"Sending to {to_addr} via Mailpit ...")
    send_email(to_addr, email["subject"], email["body"], token=email["token"])

    print("Sent!")
    print(f"Token:   {email['token']}")
    print(f"Subject: {email['subject']}")
    print(f"Open the inbox to see it: {config.MAILPIT_UI}")
