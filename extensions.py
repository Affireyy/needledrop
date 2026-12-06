"""Shared singletons used by both Flask apps (they live in the same process)."""
import config
from settings import SettingsStore
from spotify import SpotifyClient

store = SettingsStore(config.DATA_DIR / "settings.json")
spotify = SpotifyClient(
    client_id=config.CLIENT_ID,
    redirect_uri=config.REDIRECT_URI,
    token_path=config.DATA_DIR / "token.json",
    interval_fn=lambda: store.get()["poll_interval"],
)
