"""Spotify auth (Authorization Code + PKCE, no client secret needed) and a background poller."""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlencode

import requests

AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
PLAYER_URL = "https://api.spotify.com/v1/me/player"
SCOPES = "user-read-playback-state user-read-currently-playing"  # read-only: no controls


class SpotifyClient:
    def __init__(self, client_id, redirect_uri, token_path, interval_fn):
        self.client_id = client_id
        self.redirect_uri = redirect_uri
        self.token_path = Path(token_path)
        self.interval_fn = interval_fn
        self._lock = threading.RLock()
        self._pending: dict[str, str] = {}
        self._token = self._load_token()
        self._state = self._blank()
        self._started = False

    # ------------------------------------------------------------------ auth
    def login_url(self) -> str:
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(16)
        with self._lock:
            self._pending[state] = verifier
            while len(self._pending) > 10:
                self._pending.pop(next(iter(self._pending)))
        return AUTH_URL + "?" + urlencode(
            {
                "client_id": self.client_id,
                "response_type": "code",
                "redirect_uri": self.redirect_uri,
                "scope": SCOPES,
                "state": state,
                "code_challenge_method": "S256",
                "code_challenge": challenge,
            }
        )

    def handle_callback(self, code: str, state: str) -> None:
        with self._lock:
            verifier = self._pending.pop(state, None)
        if not verifier or not code:
            raise ValueError("Login expired or invalid. Click Connect Spotify to try again.")
        r = requests.post(
            TOKEN_URL,
            data={
                "client_id": self.client_id,
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self.redirect_uri,
                "code_verifier": verifier,
            },
            timeout=15,
        )
        if r.status_code != 200:
            raise ValueError(f"Spotify rejected the login ({r.status_code}): {r.text[:200]}")
        self._store_token(r.json())

    def logout(self) -> None:
        with self._lock:
            self._token = None
            self._state = self._blank()
            self.token_path.unlink(missing_ok=True)

    @property
    def connected(self) -> bool:
        return bool(self._token and self._token.get("refresh_token"))

    def _load_token(self):
        try:
            return json.loads(self.token_path.read_text())
        except (OSError, ValueError):
            return None

    def _store_token(self, data: dict) -> None:
        with self._lock:
            old = self._token or {}
            self._token = {
                "access_token": data["access_token"],
                "refresh_token": data.get("refresh_token") or old.get("refresh_token"),
                "expires_at": time.time() + int(data.get("expires_in", 3600)),
            }
            self.token_path.write_text(json.dumps(self._token))

    def _access_token(self, force=False):
        with self._lock:
            tok = self._token
            if not tok:
                return None
            if not force and tok["expires_at"] - 30 > time.time():
                return tok["access_token"]
            refresh = tok.get("refresh_token")
        if not refresh:
            return None
        r = requests.post(
            TOKEN_URL,
            data={"grant_type": "refresh_token", "refresh_token": refresh, "client_id": self.client_id},
            timeout=15,
        )
        if r.status_code == 200:
            self._store_token(r.json())
            return self._token["access_token"]
        if r.status_code in (400, 401):  # refresh token revoked / app removed
            self.logout()
            self._state["error"] = "Spotify session expired. Connect again from the dashboard."
        return None

    # --------------------------------------------------------------- polling
    @staticmethod
    def _blank():
        return {"active": False, "is_playing": False, "track": None, "progress_ms": 0,
                "device": None, "fetched_at": time.time(), "error": None}

    def start(self):
        if self._started:
            return
        self._started = True
        threading.Thread(target=self._loop, daemon=True, name="spotify-poller").start()

    def snapshot(self) -> dict:
        with self._lock:
            snap = dict(self._state)
        snap["connected"] = self.connected
        snap["server_time"] = time.time()
        return snap

    def _loop(self):
        while True:
            delay = 2.0
            try:
                delay = self._poll()
            except Exception as exc:  # network hiccups etc. - keep going
                with self._lock:
                    self._state["error"] = str(exc)[:200]
                delay = 5.0
            time.sleep(max(1.0, delay))

    def _poll(self) -> float:
        interval = float(self.interval_fn())
        token = self._access_token()
        if not token:
            with self._lock:
                err = self._state.get("error")
                self._state = self._blank()
                self._state["error"] = err if not self.connected else None
            return 2.0

        r = requests.get(
            PLAYER_URL,
            headers={"Authorization": f"Bearer {token}"},
            params={"additional_types": "episode"},
            timeout=10,
        )
        now = time.time()
        if r.status_code == 204:
            with self._lock:
                self._state = self._blank()
            return interval
        if r.status_code == 200:
            self._apply(r.json(), now)
            return interval
        if r.status_code == 401:
            self._access_token(force=True)
            return 1.0
        if r.status_code == 429:
            wait = int(r.headers.get("Retry-After", "5")) + 1
            with self._lock:
                self._state["error"] = f"Rate limited by Spotify, retrying in {wait}s"
            return float(wait)
        with self._lock:
            self._state["error"] = f"Spotify API returned {r.status_code}"
        return max(interval, 5.0)

    def _apply(self, data: dict, now: float) -> None:
        item = data.get("item")
        track = None
        if item:
            if item.get("type") == "episode":
                show = item.get("show") or {}
                artists = [show.get("name", "")]
                album = show.get("name", "")
                images = item.get("images") or show.get("images") or []
            else:
                artists = [a["name"] for a in item.get("artists", [])]
                album = (item.get("album") or {}).get("name", "")
                images = (item.get("album") or {}).get("images") or []
            track = {
                "id": item.get("id") or item.get("uri"),
                "title": item.get("name", ""),
                "artists": artists,
                "album": album,
                "cover": images[0]["url"] if images else None,
                "duration_ms": item.get("duration_ms", 0),
                "explicit": bool(item.get("explicit")),
                "url": (item.get("external_urls") or {}).get("spotify"),
            }
        elif data.get("currently_playing_type") == "ad":
            track = {"id": "ad", "title": "Advertisement", "artists": ["Spotify"], "album": "",
                     "cover": None, "duration_ms": 0, "explicit": False, "url": None}
        device = (data.get("device") or {}).get("name")
        with self._lock:
            self._state = {
                "active": track is not None,
                "is_playing": bool(data.get("is_playing")),
                "track": track,
                "progress_ms": data.get("progress_ms") or 0,
                "device": device,
                "fetched_at": now,
                "error": None,
            }
