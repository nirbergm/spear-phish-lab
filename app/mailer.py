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


def _to_html(text: str) -> str:
    """Wraps the plain text as minimal HTML and turns newlines into <br> tags.

    We send an HTML part now so we are ready for the tracking pixel (an <img> tag)
    that we will add to the email in stage ג'.
    """
    return "<html><body>" + text.replace("\n", "<br>\n") + "</body></html>"


def send_email(to_addr: str, subject: str, body: str, sender: str = DEFAULT_SENDER) -> EmailMessage:
    """Builds a multipart email (plain + HTML) and sends it through Mailpit."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_addr

    msg.set_content(body)                                # the text/plain part
    msg.add_alternative(_to_html(body), subtype="html")  # the text/html part

    # Connect to Mailpit. No login and no TLS — it is a local lab server.
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as smtp:
        smtp.send_message(msg)

    return msg


# ---------- Manual test run: python -m app.mailer ----------
if __name__ == "__main__":
    from app.ai_engine import SAMPLE_PROFILES, generate_email

    profile = SAMPLE_PROFILES[0]
    to_addr = "dana.levy@example.com"  # dummy lab recipient

    print(f"Generating an email for {profile.full_name} ...")
    email = generate_email(profile)

    print(f"Sending to {to_addr} via Mailpit ({config.SMTP_HOST}:{config.SMTP_PORT}) ...")
    send_email(to_addr, email["subject"], email["body"])

    print("Sent!")
    print(f"Subject: {email['subject']}")
    print(f"Open the inbox to see it: {config.MAILPIT_UI}")
