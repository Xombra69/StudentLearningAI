"""Settings, read from backend/.env or from the server's environment."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]      # the backend folder
load_dotenv(BASE_DIR / ".env")

UPLOAD_DIR = BASE_DIR / "data" / "uploads"      # files waiting to be read
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY", "")

# Must be exactly "local" until real sign-in exists (step 6)
APP_ENV = os.getenv("APP_ENV", "")
WEB_ORIGINS = [o.strip() for o in os.getenv("WEB_ORIGINS", "http://localhost:3000").split(",")
               if o.strip()]
