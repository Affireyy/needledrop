"""The dashboard server: Spotify login, settings editor and live preview."""
from urllib.parse import quote

from flask import Flask, jsonify, redirect, render_template, request

import config
from extensions import spotify, store
from settings import GROUPS, PRESETS


def create_dashboard_app() -> Flask:
    app = Flask(__name__)
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    @app.after_request
    def no_cache(resp):
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/")
    def index():
        return render_template("dashboard.html", card_port=config.CARD_PORT, redirect_uri=config.REDIRECT_URI)

    # ---- Spotify auth
    @app.get("/login")
    def login():
        return redirect(spotify.login_url())

    @app.get("/callback")
    def callback():
        if request.args.get("error"):
            return redirect("/?error=" + quote("Spotify login was cancelled."))
        try:
            spotify.handle_callback(request.args.get("code", ""), request.args.get("state", ""))
        except Exception as exc:
            return redirect("/?error=" + quote(str(exc)))
        return redirect("/")

    @app.post("/api/logout")
    def logout():
        request.get_json(force=False, silent=False)  # JSON-only => no cross-site form posts
        spotify.logout()
        return jsonify(ok=True)

    @app.get("/api/status")
    def status():
        return jsonify(spotify.snapshot())

    # ---- settings
    @app.get("/api/schema")
    def schema():
        return jsonify(groups=GROUPS, presets=list(PRESETS))

    @app.get("/api/settings")
    def get_settings():
        return jsonify(store.get())

    @app.patch("/api/settings")
    def patch_settings():
        return jsonify(store.update(request.get_json(silent=False) or {}))

    @app.post("/api/settings/reset")
    def reset_settings():
        body = request.get_json(silent=False) or {}
        return jsonify(store.reset(body.get("keys")))

    @app.post("/api/settings/import")
    def import_settings():
        return jsonify(store.replace(request.get_json(silent=False) or {}))

    @app.post("/api/preset")
    def preset():
        name = (request.get_json(silent=False) or {}).get("name", "")
        try:
            return jsonify(store.apply_preset(name))
        except KeyError:
            return jsonify(error="Unknown preset"), 404

    return app
