<p align="center">
  <img src="static/needledrop-mark.svg" width="96" height="96" alt="Needledrop logo">
</p>

<h1 align="center">Needledrop</h1>

A Spotify **now-playing card** you can put on any screen, with an obsessive amount of customization.

- **Two sites, two ports.** The card (`:5000`) is what you show on a display. The dashboard (`:5001`) is where you tweak it, with a live preview.
- **Scales to any display.** The card is measured and scaled to fit the screen, from a 480×320 mini display to an ultrawide TV.
- **~140 settings.** Hex colors, pixel sizes, opacities, what to show, fonts, animations, even custom CSS.
- **Display only, no controls.** Needledrop asks Spotify for read-only access and has no play/pause/skip buttons.
- **Client ID only.** It uses Spotify's PKCE login, so there is no client secret to store or leak.

## Quick start

```bash
git clone https://github.com/<you>/needledrop.git
cd needledrop
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # then add your Client ID
python run.py
```

Open the dashboard at <http://127.0.0.1:5001>, click **Connect Spotify**, then open the card at <http://127.0.0.1:5000>.

### Get a Spotify Client ID

1. Go to the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and create an app.
2. Add this **Redirect URI** to the app: `http://127.0.0.1:5001/callback`
   (Spotify requires the loopback IP `127.0.0.1`, not `localhost`.)
3. Tick **Web API** as the API in use.
4. Copy the **Client ID** into `.env` as `SPOTIFY_CLIENT_ID`.
5. While your app is in development mode, add your Spotify account under **User Management** in the app settings, otherwise login is refused.

Needledrop will not start without `SPOTIFY_CLIENT_ID`.

## Configuration

Set in `.env` (see `.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `SPOTIFY_CLIENT_ID` | *(required)* | Client ID of your Spotify app |
| `CARD_PORT` | `5000` | Port of the now-playing card |
| `DASHBOARD_PORT` | `5001` | Port of the dashboard |
| `CARD_HOST` | `0.0.0.0` | Card listens on the network so other devices can open it |
| `DASHBOARD_HOST` | `127.0.0.1` | Dashboard is local only by default |
| `SPOTIFY_REDIRECT_URI` | `http://127.0.0.1:<DASHBOARD_PORT>/callback` | Must match the URI registered in your Spotify app |

If you change `DASHBOARD_PORT`, update the Redirect URI in the Spotify dashboard to match.

## Showing the card on a display

- **Any browser:** open `http://<this-computer-ip>:5000` on the device (a Raspberry Pi, tablet, smart TV, spare monitor). Go fullscreen (F11).
- **Kiosk mode (Chromium):** `chromium --kiosk http://<ip>:5000`
- **OBS / streaming:** add a *Browser Source* with the card URL, match the canvas size, and in the dashboard set **Page & custom CSS → Page background opacity** to `0` for a transparent overlay.

The dashboard is only needed for setup. Close it whenever you like; settings are saved and the card keeps running.

## Connecting Spotify on a Raspberry Pi (or any other computer)

Spotify only allows plain-http redirect URIs on `127.0.0.1`, so after you log in it always sends your browser to
`http://127.0.0.1:5001/callback`. If Needledrop runs on a different machine than your browser, that address points
at *your* computer instead of the Pi. You only need to work around this **once**: the login token is saved in `data/`
on the machine running Needledrop and survives restarts.

First make the dashboard reachable from your network. On the Pi, set this in `.env` and restart Needledrop
(`sudo systemctl restart needledrop`, or stop and re-run `python run.py`):

```
DASHBOARD_HOST=0.0.0.0
```

Then pick one of the two methods.

### Method 1: swap the address in the redirect URL

1. On your computer, open `http://<pi-ip>:5001` and click **Connect Spotify**, then approve the login.
2. Your browser lands on an error page at `http://127.0.0.1:5001/callback?code=...&state=...`. Leave the tab open.
3. In the address bar, replace `127.0.0.1` with the Pi's IP and press Enter. Keep everything after it exactly as it is:
   ```
   http://<pi-ip>:5001/callback?code=...&state=...
   ```
4. The dashboard loads and shows **Spotify connected**.

The code in the URL is single-use and expires quickly, so do step 3 right away. If it fails, click **Connect Spotify** again and retry.

### Method 2: SSH tunnel

Run this on your computer and leave it open (stop anything already using local port 5001 first):

```bash
ssh -L 5001:127.0.0.1:5001 <user>@<pi-ip>
```

Open `http://127.0.0.1:5001` in your browser and click **Connect Spotify**. Because your computer's port 5001 is forwarded to the Pi, the redirect lands in the right place.
With this method you can keep `DASHBOARD_HOST=127.0.0.1` (the default) so the dashboard stays private.

### After connecting

Close the tunnel if you used one. You can change settings at `http://<pi-ip>:5001` (if `DASHBOARD_HOST=0.0.0.0`) and the card keeps working at `http://<pi-ip>:5000`.
The dashboard has no password, so anyone on your network can change settings while it is exposed. Set `DASHBOARD_HOST` back to `127.0.0.1` when you're done if that matters to you.

## What you can customize

| Section | Examples |
| --- | --- |
| **Layout & scaling** | cover left/right/top, auto-scale mode, scale multiplier, position on screen, margin, px nudges, card width/height, padding, gap, text alignment |
| **Card background** | solid, gradient, blurred album art, transparent; color, opacity, frosted-glass blur, corner radius, gradient that follows the album color |
| **Border** | width, style, color, opacity, album color |
| **Shadow & glow** | offset, blur, spread, color, opacity, glow in the album color |
| **Album cover** | show/hide, size, circle or radius, opacity, border, shadow, vinyl-style spin |
| **Fonts & text** | built-in stacks, any Google Font, marquee/ellipsis/wrap, artist separator, text shadow |
| **Song title / Artist / Album** | show/hide, size, weight, color, opacity, letter spacing, uppercase |
| **Progress bar** | width, height, radius, track/fill colors and opacity, album-color fill, knob, timestamps, countdown mode |
| **Label, logo & extras** | "Now playing" label text and style, equalizer bars, Spotify logo (color, size, corner), playback device |
| **Behavior & animation** | polling interval, idle behavior, hide while paused, fade timings, track-change animation |
| **Page & custom CSS** | page background and opacity, hide cursor, your own CSS |

Every setting has a reset button, there are one-click presets (Glass, Album blur, Neon, Vinyl, Minimal, Poster), and you can export/import your setup as JSON.
The preview can simulate different display sizes and shows a demo song when nothing is playing, so you can design without music on.

## How it works

```
 Spotify API  <--- poller thread (read-only) ---+
                                                |
        +---------------------------------------+-------------------+
        |  card server :5000 (GET only)         |  dashboard :5001  |
        |  /            card page               |  /     settings UI|
        |  /api/state   playback + settings ver |  /login Spotify   |
        |  /api/settings                        |  /api/settings    |
        |  /api/cover   album-art proxy         |  /api/preset ...  |
        +---------------------------------------+-------------------+
                         shared in-process settings + token store (data/)
```

- One background thread polls Spotify's player endpoint; the card page polls the local server once a second and smoothly interpolates the progress bar in between.
- Settings are a single schema in `settings.py`. The dashboard UI and the validation are generated from it. To add a setting, add one field there and use it in `static/card.js`.
- Your token and settings live in `data/` (git-ignored).

## Project layout

```
needledrop/
├── run.py                  # starts both servers
├── config.py               # env vars
├── spotify.py              # PKCE login, token refresh, poller
├── settings.py             # settings schema, presets, storage
├── extensions.py           # shared singletons
├── card.py                 # card Flask app (port 5000)
├── dashboard.py            # dashboard Flask app (port 5001)
├── templates/              # card.html, dashboard.html
├── static/                 # card.js/css, dashboard.js/css, needledrop-mark.svg (logo)
├── deploy/needledrop.service   # systemd unit
├── requirements.txt
└── .env.example
```

## Run as a service (Linux / systemd)

Start Needledrop at boot, restart it if it crashes, and use the project's `.venv`.
Run these from the project folder, after creating `.venv` and `.env`:

```bash
# 1. Copy the service file into systemd
sudo cp deploy/needledrop.service /etc/systemd/system/needledrop.service

# 2. Fill in your user and project path (the file has __USER__ and __APP_DIR__ placeholders)
sudo sed -i "s|__USER__|$USER|g; s|__APP_DIR__|$(pwd)|g" /etc/systemd/system/needledrop.service

# 3. Reload systemd, then enable (start at boot) and start it now
sudo systemctl daemon-reload
sudo systemctl enable needledrop
sudo systemctl start needledrop
```

Check that it's running:

```bash
systemctl status needledrop
journalctl -u needledrop -f      # live logs (Ctrl+C to exit)
```

Other commands: `sudo systemctl restart needledrop`, `sudo systemctl stop needledrop`, `sudo systemctl disable needledrop`.
After you change the code or `.env`, run `sudo systemctl restart needledrop`.
Connect Spotify once from the dashboard; the token is saved in `data/` and survives restarts.

## Troubleshooting

- **"INVALID_CLIENT: Invalid redirect URI"**: the Redirect URI in your Spotify app must match exactly, including `127.0.0.1` and the port.
- **Connect Spotify sends me to a dead `127.0.0.1` page** (Needledrop running on another machine): see [Connecting Spotify on a Raspberry Pi](#connecting-spotify-on-a-raspberry-pi-or-any-other-computer).
- **Login refused / 403**: add your account under *User Management* in your Spotify app (development mode).
- **Card says "Nothing playing"**: Spotify only reports a player when a device is active. Press play in any Spotify app.
- **Card unreachable from another device**: allow the card port through your firewall and use the computer's LAN IP.
- **Google Font doesn't load**: the display device needs internet access, and the name must match the Google Fonts spelling.
- **Rate limited**: raise **Behavior → Spotify check interval**.

## Notes

The card server is read-only and listens on your network by default, so anyone on your LAN can see what you are playing. Set `CARD_HOST=127.0.0.1` to keep it local. The dashboard can change settings, so leave `DASHBOARD_HOST` on `127.0.0.1` unless you trust your network.

Not affiliated with Spotify. Spotify is a trademark of Spotify AB.

## License

MIT, see [LICENSE](LICENSE).