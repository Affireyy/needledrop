import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "").strip()

CARD_HOST = os.getenv("CARD_HOST", "0.0.0.0")
CARD_PORT = int(os.getenv("CARD_PORT", "5000"))
DASHBOARD_HOST = os.getenv("DASHBOARD_HOST", "127.0.0.1")
DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", "5001"))

# Spotify only accepts loopback IPs (127.0.0.1) for http redirect URIs, not "localhost".
REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", "").strip() or f"http://127.0.0.1:{DASHBOARD_PORT}/callback"
