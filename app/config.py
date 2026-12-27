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
