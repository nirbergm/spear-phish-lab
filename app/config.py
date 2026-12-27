"""
Project configuration — loaded once from the .env file.
Every other module imports from here, so there are no magic values scattered around.
"""
import os
from dotenv import load_dotenv

# Load the variables from the .env file into the process environment
load_dotenv()

# Local Ollama server address (the "brain" that generates the text)
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# Name of the model we use
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")

# Base URL of our lab server — this goes into the tracking links inside the emails
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")

# Mailpit — the local SMTP server we send to, and its web inbox.
# int(...) is needed because environment variables are always strings.
SMTP_HOST = os.getenv("SMTP_HOST", "localhost")
SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))
MAILPIT_UI = os.getenv("MAILPIT_UI", "http://localhost:8025")

# Path to the local SQLite database file (relative to the project root)
DB_PATH = os.getenv("DB_PATH", "data/campaign.db")
