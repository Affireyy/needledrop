"""The card server: serves the now-playing card page and its read-only JSON API."""
import threading
from collections import OrderedDict
from urllib.parse import urlparse

import requests
from flask import Flask, Response, abort, jsonify, render_template, request

from extensions import spotify, store

_covers: "OrderedDict[str, tuple[bytes, str]]" = OrderedDict()
_covers_lock = threading.Lock()


def _allowed_image_host(url: str) -> bool:
    p = urlparse(url)
    host = p.hostname or ""
    return p.scheme == "https" and (host == "scdn.co" or host.endswith(".scdn.co") or host.endswith(".spotifycdn.com"))


def create_card_app() -> Flask:
    app = Flask(__name__)
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    @app.after_request
    def no_cache(resp):
        if request.path.startswith("/api/state") or request.path.startswith("/api/settings"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/")
    def index():
        return render_template("card.html")

    @app.get("/api/state")
    def state():
        snap = spotify.snapshot()
        snap["settings_version"] = store.version
        return jsonify(snap)

    @app.get("/api/settings")
    def settings():
        return jsonify(store.get())

    @app.get("/api/cover")
    def cover():
        """Same-origin proxy for album art so the page can read pixels to find the album color."""
        url = request.args.get("url", "")
        if not _allowed_image_host(url):
            abort(400)
        with _covers_lock:
            hit = _covers.get(url)
        if hit is None:
            r = requests.get(url, timeout=10)
            if r.status_code != 200:
                abort(502)
            hit = (r.content, r.headers.get("Content-Type", "image/jpeg"))
            with _covers_lock:
                _covers[url] = hit
                while len(_covers) > 16:
                    _covers.popitem(last=False)
        return Response(hit[0], mimetype=hit[1], headers={"Cache-Control": "public, max-age=86400"})

    return app
