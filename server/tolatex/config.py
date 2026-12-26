import os
from pathlib import Path

from dotenv import load_dotenv

SERVER_DIR = Path(__file__).resolve().parent.parent

# Real environment variables win, then server/.env, then the prototype's file.
load_dotenv(SERVER_DIR / ".env")
load_dotenv(SERVER_DIR.parent / "backend" / ".env")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "")
# minimal, low, medium or high. Empty leaves it to the model.
GEMINI_THINKING = os.environ.get("GEMINI_THINKING", "low")

SANDBOX_IMAGE = os.environ.get("SANDBOX_IMAGE", "tolatex-sandbox")
COMPILE_TIMEOUT_S = int(os.environ.get("COMPILE_TIMEOUT_S", "20"))
MAX_COMPILES = int(os.environ.get("MAX_COMPILES", "2"))

MAX_REPAIRS = 3
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_BODY_CHARS = 200_000
