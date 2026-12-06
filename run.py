"""Needledrop entry point: starts the card server and the dashboard server."""
import logging
import sys
import threading

from werkzeug.serving import make_server

import config
from card import create_card_app
from dashboard import create_dashboard_app
from extensions import spotify


def _serve(app, host, port):
    make_server(host, port, app, threaded=True).serve_forever()


def main():
    if not config.CLIENT_ID:
        print(
            "\n  Needledrop needs a Spotify Client ID.\n\n"
            "  1. Create an app at https://developer.spotify.com/dashboard\n"
            f"  2. Add this Redirect URI to it:  {config.REDIRECT_URI}\n"
            "  3. Copy .env.example to .env and set SPOTIFY_CLIENT_ID=<your client id>\n"
        )
        sys.exit(1)

    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    spotify.start()

    threading.Thread(
        target=_serve,
        args=(create_card_app(), config.CARD_HOST, config.CARD_PORT),
        daemon=True,
    ).start()

    print(
        "\n  Needledrop is running\n"
        f"    Card       http://127.0.0.1:{config.CARD_PORT}\n"
        f"    Dashboard  http://127.0.0.1:{config.DASHBOARD_PORT}\n"
        "    Press Ctrl+C to stop.\n"
    )
    try:
        _serve(create_dashboard_app(), config.DASHBOARD_HOST, config.DASHBOARD_PORT)
    except KeyboardInterrupt:
        print("\n  Bye.")


if __name__ == "__main__":
    main()
