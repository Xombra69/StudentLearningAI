"""Settings, read from backend/.env or from the server's environment."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]      # the backend folder
load_dotenv(BASE_DIR / ".env")

UPLOAD_DIR = BASE_DIR / "data" / "uploads"      # files waiting to be read
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY", "")

FIREBASE_ADMIN_JSON = os.getenv("FIREBASE_ADMIN_JSON", "")       # on a server
FIREBASE_ADMIN_FILE = BASE_DIR / "firebase-admin.json"          # on this computer

# "local" on your own computer, "production" on a server
APP_ENV = os.getenv("APP_ENV", "")
ALLOWED_HOSTS = [h.strip() for h in (
    os.getenv("ALLOWED_HOSTS") or os.getenv("RENDER_EXTERNAL_HOSTNAME")     # Render sets this
    or "localhost,127.0.0.1").split(",")
                 if h.strip()]
WEB_ORIGINS = [o.strip() for o in os.getenv("WEB_ORIGINS", "http://localhost:3000").split(",")
               if o.strip()]
