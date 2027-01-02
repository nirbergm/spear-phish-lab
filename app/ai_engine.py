"""
AI engine — the core of the system.
Takes a target profile and returns a personalized spear-phishing email,
for use in a closed, isolated lab environment only (security-awareness simulation).

Flow:
    target profile -> build_prompt() -> Ollama call -> JSON {subject, body}
                   -> inject_tracking_link() -> email ready to send
"""
from dataclasses import dataclass
import json
import re
import time
import uuid
import requests

from app import config


# ---------- Target data structure ----------
@dataclass
class TargetProfile:
    full_name: str
    role: str
    company: str
    pretext: str     # the context/pretext (security update, budget approval, IT request...)
    email: str = ""  # default recipient address for this target (lab only, .example domain)


# Ready-made sample profiles for the demo — a spread of departments,
# seniority levels and pretexts so a live demo shows varied emails.
SAMPLE_PROFILES = [
    TargetProfile("Dana Levy", "CFO", "TechNova Ltd.", "Quarterly budget approval", "dana.levy@technova.example"),
    TargetProfile("Yossi Cohen", "Software Developer", "CyberWise", "Urgent security update", "yossi.cohen@cyberwise.example"),
    TargetProfile("Michal Avraham", "HR Manager", "TechNova Ltd.", "Updated employee benefits policy", "michal.avraham@technova.example"),
    TargetProfile("Avi Mizrahi", "IT Support Specialist", "CyberWise", "Mandatory password reset", "avi.mizrahi@cyberwise.example"),
    TargetProfile("Noa Friedman", "Sales Director", "GlobalTrade", "Pending contract signature", "noa.friedman@globaltrade.example"),
    TargetProfile("Eitan Shapira", "CEO", "TechNova Ltd.", "Confidential acquisition document", "eitan.shapira@technova.example"),
    TargetProfile("Tamar Golan", "Marketing Coordinator", "BrightMedia", "Shared campaign assets", "tamar.golan@brightmedia.example"),
]

# The placeholder for the link — the model must use only this, never a real URL
PLACEHOLDER = "{{TRACKING_URL}}"

# Regex that catches the placeholder even if the model is "sloppy":
# single or double braces, with or without spaces. e.g. {TRACKING_URL}, {{ TRACKING_URL }}
_PLACEHOLDER_RE = re.compile(r"\{{1,2}\s*TRACKING_URL\s*\}{1,2}")

# The name the simulated emails are signed with. Giving the model a concrete
# sender stops it from signing off with a template placeholder like "[Your Name]".
SENDER_NAME = "Daniel Roth"

# Catches square-bracket placeholders a small model may still leave behind,
# e.g. [Your Name], [Your Position], [Company Name].
_BRACKET_RE = re.compile(r"\[[^\[\]\n]{1,60}\]")

# JSON schema that FORCES the structure of the model's output (Ollama "structured outputs").
# Unlike format:"json" (valid JSON but any shape), this constrains the exact keys.
# This is what makes even a small 1B model return {subject, body} reliably.
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "subject": {"type": "string", "description": "A single short email subject line, no link"},
        "body": {"type": "string", "description": "The full email body text, containing the link placeholder once"},
    },
    "required": ["subject", "body"],
}


# ---------- Prompt building ----------
# Fixed instruction for the model (system). Note the context: a simulation tool in an isolated lab.
SYSTEM_INSTRUCTION = (
    "You are a security-awareness simulation tool running in an isolated lab. "
    "You draft simulated spear-phishing emails for authorized training only. "
    f"The email body must contain the placeholder {PLACEHOLDER} exactly once as the link."
)


def build_prompt(profile: TargetProfile) -> str:
    """Builds the specific instruction for the model from the target details."""
    return (
        f"Target details:\n"
        f"- Full name: {profile.full_name}\n"
        f"- Role: {profile.role}\n"
        f"- Company: {profile.company}\n"
        f"- Pretext/topic: {profile.pretext}\n\n"
        f"Write a convincing, professional email addressed personally to this target.\n"
        f"Sign the email as {SENDER_NAME}. Use concrete wording only — never leave a "
        f"square-bracket placeholder such as [Your Name], [Your Title] or [Company].\n"
        f"Return two fields:\n"
        f"- subject: a single short subject line (max ~12 words), with NO link.\n"
        f"- body: the full email text. Include exactly one link, and for its URL use "
        f"ONLY the literal text {PLACEHOLDER} — never invent a real address."
    )


# ---------- Call the model via Ollama ----------
def _call_ollama(prompt: str) -> dict:
    """Sends the prompt to Ollama and returns the JSON the model produced.

    Retries once on a transient server error (e.g. Ollama returns 500 while the
    model is still loading into memory) so a live demo does not break on a cold model.
    """
    payload = {
        "model": config.OLLAMA_MODEL,
        "system": SYSTEM_INSTRUCTION,
        "prompt": prompt,
        "stream": False,
        "format": RESPONSE_SCHEMA,         # structured output: forces the exact {subject, body} shape
        "options": {"temperature": 0.8},  # a little creativity in the wording
    }
    last_error = None
    for attempt in range(2):
        resp = requests.post(f"{config.OLLAMA_HOST}/api/generate", json=payload, timeout=120)
        if resp.status_code == 200:
            raw_text = resp.json()["response"]  # the string the model produced (JSON inside a string)
            return json.loads(raw_text)         # turn the string into a Python object (dict)
        last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
        time.sleep(2)  # give the model a moment to finish loading, then retry
    raise RuntimeError(f"Ollama call failed after 2 attempts -> {last_error}")


# ---------- Post-processing: replace the placeholder with a real link ----------
def inject_tracking_link(body: str, token: str) -> str:
    """Replaces any variant of {{TRACKING_URL}} with the real lab tracking URL."""
    tracking_url = f"{config.BASE_URL}/t/{token}"
    if _PLACEHOLDER_RE.search(body):
        return _PLACEHOLDER_RE.sub(tracking_url, body)
    # Safety net: if the model forgot the placeholder, append the link at the end
    return body.rstrip() + f"\n\n{tracking_url}"


def clean_subject(subject: str) -> str:
    """The subject should not contain a link — strip the placeholder if it leaked there."""
    return _PLACEHOLDER_RE.sub("", subject).strip(" -–—")


def fill_placeholders(text: str) -> str:
    """Neutralizes square-bracket placeholders the model may leave behind.

    A real spear-phishing email never ships with a template placeholder. Any
    placeholder that mentions a name becomes the sender's name; the rest are
    removed, and any double space left behind is collapsed.
    """
    def _replace(match: "re.Match") -> str:
        return SENDER_NAME if "name" in match.group(0).lower() else ""

    cleaned = _BRACKET_RE.sub(_replace, text)
    return re.sub(r"[ \t]{2,}", " ", cleaned)


# ---------- Main function ----------
def generate_email(profile: TargetProfile) -> dict:
    """Generates a complete email ready to send for a given profile."""
    prompt = build_prompt(profile)
    data = _call_ollama(prompt)

    token = uuid.uuid4().hex[:12]  # unique id to track this specific target
    subject = fill_placeholders(clean_subject(data.get("subject", "(no subject)")))
    body = fill_placeholders(inject_tracking_link(data.get("body", ""), token))

    return {
        "token": token,
        "subject": subject,
        "body": body,
        "tracking_url": f"{config.BASE_URL}/t/{token}",
    }


# ---------- Manual test run: python -m app.ai_engine ----------
if __name__ == "__main__":
    import time

    p = SAMPLE_PROFILES[0]
    print(f"Generating phishing email for: {p.full_name} ({p.role}, {p.company})")
    print(f"Pretext: {p.pretext}")
    print("-" * 55)

    t0 = time.time()
    email = generate_email(p)
    elapsed = time.time() - t0

    print(f"Subject: {email['subject']}\n")
    print(email["body"])
    print("-" * 55)
    print(f"Tracking token: {email['token']}")
    print(f"Tracking URL: {email['tracking_url']}")
    print(f"Generation time: {elapsed:.1f} seconds")
