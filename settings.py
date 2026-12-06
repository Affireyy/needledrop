"""Settings schema (drives the dashboard UI), defaults, presets and persistence."""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


# ----------------------------------------------------------------- field helpers
def _f(kind, key, label, default, **extra):
    return {"key": key, "label": label, "type": kind, "default": default, **extra}


def color(key, label, default, **kw):
    return _f("color", key, label, default, **kw)


def num(key, label, default, lo, hi, step=1, unit="px", **kw):
    return _f("number", key, label, default, min=lo, max=hi, step=step, unit=unit, **kw)


def pct(key, label, default, lo=0, hi=100, **kw):
    return num(key, label, default, lo, hi, 1, "%", **kw)


def toggle(key, label, default, **kw):
    return _f("toggle", key, label, default, **kw)


def select(key, label, default, options, **kw):
    return _f("select", key, label, default, options=[{"value": v, "label": l} for v, l in options], **kw)


def text(key, label, default, placeholder="", **kw):
    return _f("text", key, label, default, placeholder=placeholder, **kw)


def area(key, label, default, placeholder="", **kw):
    return _f("textarea", key, label, default, placeholder=placeholder, **kw)


WEIGHTS = [("300", "Light"), ("400", "Regular"), ("500", "Medium"), ("600", "Semibold"),
           ("700", "Bold"), ("800", "Extra bold"), ("900", "Black")]
BORDER_STYLES = [("solid", "Solid"), ("dashed", "Dashed"), ("dotted", "Dotted"), ("double", "Double")]


def _text_fields(name, label, size, col, opacity, weight, show):
    return [
        toggle(f"show_{name}", f"Show {label}", show),
        num(f"{name}_size", "Font size", size, 8, 300),
        select(f"{name}_weight", "Weight", weight, WEIGHTS),
        color(f"{name}_color", "Color", col),
        pct(f"{name}_opacity", "Opacity", opacity),
        num(f"{name}_letter_spacing", "Letter spacing", 0, -5, 30, 0.5),
        toggle(f"{name}_uppercase", "Uppercase", False),
    ]


# ----------------------------------------------------------------------- schema
GROUPS = [
    {"id": "layout", "title": "Layout & scaling", "fields": [
        select("layout", "Layout", "horizontal", [("horizontal", "Cover left"), ("horizontal-reverse", "Cover right"), ("vertical", "Cover on top")]),
        select("scale_mode", "Auto-scale mode", "fit", [("fit", "Fit display (grow & shrink)"), ("shrink", "Only shrink to fit"), ("fit-width", "Match display width"), ("fit-height", "Match display height"), ("none", "No scaling (1:1)")],
               hint="Scaling keeps the whole card in view on any screen size."),
        pct("scale_multiplier", "Scale multiplier", 100, 10, 300),
        select("position", "Position on display", "center", [("center", "Center"), ("top-left", "Top left"), ("top-center", "Top center"), ("top-right", "Top right"), ("center-left", "Center left"), ("center-right", "Center right"), ("bottom-left", "Bottom left"), ("bottom-center", "Bottom center"), ("bottom-right", "Bottom right")]),
        num("viewport_padding", "Margin around card", 24, 0, 400),
        num("offset_x", "Nudge horizontally", 0, -1000, 1000),
        num("offset_y", "Nudge vertically", 0, -1000, 1000),
        num("card_width", "Card width", 620, 160, 2400),
        num("card_height", "Card height (0 = auto)", 0, 0, 1600),
        num("card_padding", "Inner padding", 24, 0, 200),
        num("gap", "Gap between cover and text", 24, 0, 200),
        select("text_align", "Text alignment", "left", [("left", "Left"), ("center", "Center"), ("right", "Right")]),
        select("vertical_align", "Text vertical alignment", "center", [("top", "Top"), ("center", "Center"), ("bottom", "Bottom")]),
    ]},
    {"id": "background", "title": "Card background", "fields": [
        select("bg_mode", "Background type", "solid", [("solid", "Solid color"), ("gradient", "Gradient"), ("album-blur", "Blurred album cover"), ("transparent", "None (transparent)")]),
        color("bg_color", "Color", "#121212"),
        color("bg_color2", "Gradient end color", "#0b3d1e"),
        toggle("bg_use_accent", "Gradient end follows album color", False),
        num("bg_gradient_angle", "Gradient angle", 135, 0, 360, 1, "deg"),
        pct("bg_opacity", "Opacity", 92),
        num("bg_album_blur", "Album blur amount", 40, 0, 200),
        pct("bg_album_brightness", "Album brightness", 55, 0, 200),
        num("backdrop_blur", "Frosted glass blur", 0, 0, 100, hint="Blurs whatever is behind the card. Works best with a low-opacity background."),
        num("radius", "Corner radius", 28, 0, 300),
    ]},
    {"id": "border", "title": "Border", "fields": [
        num("border_width", "Width", 1, 0, 40),
        select("border_style", "Style", "solid", BORDER_STYLES),
        color("border_color", "Color", "#ffffff"),
        toggle("border_use_accent", "Use album color", False),
        pct("border_opacity", "Opacity", 12),
    ]},
    {"id": "shadow", "title": "Shadow & glow", "fields": [
        toggle("shadow_enabled", "Drop shadow", True),
        num("shadow_x", "Offset X", 0, -200, 200),
        num("shadow_y", "Offset Y", 20, -200, 200),
        num("shadow_blur", "Blur", 50, 0, 300),
        num("shadow_spread", "Spread", -10, -200, 200),
        color("shadow_color", "Color", "#000000"),
        pct("shadow_opacity", "Opacity", 50),
        toggle("glow_enabled", "Glow in album color", False),
        num("glow_size", "Glow size", 40, 0, 300),
        pct("glow_opacity", "Glow opacity", 55),
    ]},
    {"id": "cover", "title": "Album cover", "fields": [
        toggle("show_cover", "Show album cover", True),
        num("cover_size", "Size", 220, 24, 1200),
        toggle("cover_circle", "Make it a circle", False),
        num("cover_radius", "Corner radius", 18, 0, 600),
        pct("cover_opacity", "Opacity", 100),
        num("cover_border_width", "Border width", 0, 0, 40),
        color("cover_border_color", "Border color", "#ffffff"),
        pct("cover_border_opacity", "Border opacity", 20),
        toggle("cover_shadow", "Cover shadow", True),
        num("cover_shadow_y", "Shadow offset Y", 12, -100, 100),
        num("cover_shadow_blur", "Shadow blur", 30, 0, 200),
        color("cover_shadow_color", "Shadow color", "#000000"),
        pct("cover_shadow_opacity", "Shadow opacity", 45),
        toggle("cover_spin", "Spin like a record while playing", False),
        num("cover_spin_speed", "Seconds per rotation", 14, 1, 120, 1, "s"),
    ]},
    {"id": "fonts", "title": "Fonts & text behavior", "fields": [
        select("font_family", "Font", "system", [("system", "System UI"), ("rounded", "Rounded"), ("serif", "Serif"), ("mono", "Monospace")]),
        text("google_font", "Google Font name", "", "e.g. Poppins, Space Grotesk, Playfair Display",
             hint="Overrides the font above. Needs internet access on the display device."),
        select("text_overflow", "Long text", "marquee", [("marquee", "Scroll (marquee)"), ("ellipsis", "Cut off with …"), ("wrap", "Wrap onto more lines")]),
        num("marquee_speed", "Marquee speed", 40, 5, 400, 1, "px/s"),
        num("text_gap", "Space between text lines", 6, 0, 80),
        toggle("show_all_artists", "Show every artist", True),
        text("artist_separator", "Artist separator", ", "),
        toggle("text_shadow", "Text shadow", False),
        num("text_shadow_y", "Shadow offset Y", 2, -50, 50),
        num("text_shadow_blur", "Shadow blur", 8, 0, 100),
        color("text_shadow_color", "Shadow color", "#000000"),
        pct("text_shadow_opacity", "Shadow opacity", 50),
    ]},
    {"id": "title", "title": "Song title", "fields": _text_fields("title", "song title", 38, "#ffffff", 100, "700", True)},
    {"id": "artist", "title": "Artist", "fields": _text_fields("artist", "artist", 24, "#b3b3b3", 100, "500", True)},
    {"id": "album", "title": "Album name", "fields": _text_fields("album", "album name", 18, "#8a8a8a", 100, "400", False)},
    {"id": "progress", "title": "Progress bar", "fields": [
        toggle("show_progress", "Show progress bar", True),
        pct("progress_width", "Width", 100, 5, 100),
        num("progress_height", "Height", 6, 1, 80),
        num("progress_radius", "Corner radius", 99, 0, 99),
        num("progress_margin_top", "Space above", 22, 0, 200),
        color("progress_track_color", "Track color", "#ffffff"),
        pct("progress_track_opacity", "Track opacity", 18),
        color("progress_fill_color", "Fill color", "#1db954"),
        pct("progress_fill_opacity", "Fill opacity", 100),
        toggle("progress_use_accent", "Fill follows album color", False),
        toggle("show_knob", "Show knob", False),
        num("knob_size", "Knob size", 14, 2, 80),
        color("knob_color", "Knob color", "#ffffff"),
        toggle("show_time", "Show timestamps", True),
        toggle("show_remaining", "Count down remaining time", False),
        num("time_size", "Timestamp size", 14, 6, 100),
        color("time_color", "Timestamp color", "#b3b3b3"),
        pct("time_opacity", "Timestamp opacity", 100),
    ]},
    {"id": "extras", "title": "Label, logo & extras", "fields": [
        toggle("show_label", "Show label", True),
        text("label_text", "Label text", "Now playing"),
        num("label_size", "Label size", 14, 6, 100),
        color("label_color", "Label color", "#1db954"),
        toggle("label_use_accent", "Label follows album color", False),
        pct("label_opacity", "Label opacity", 100),
        num("label_letter_spacing", "Label letter spacing", 1.5, -5, 30, 0.5),
        toggle("label_uppercase", "Label uppercase", False),
        toggle("show_equalizer", "Animated equalizer bars", True),
        num("eq_size", "Equalizer height", 16, 6, 100),
        color("eq_color", "Equalizer color", "#1db954"),
        toggle("eq_use_accent", "Equalizer follows album color", False),
        toggle("show_logo", "Show Spotify logo", True),
        num("logo_size", "Logo size", 28, 8, 200),
        color("logo_color", "Logo color", "#1db954"),
        pct("logo_opacity", "Logo opacity", 100),
        select("logo_position", "Logo position", "top-right", [("top-right", "Top right"), ("top-left", "Top left"), ("bottom-right", "Bottom right"), ("bottom-left", "Bottom left")]),
        num("logo_inset", "Logo distance from edge", 20, 0, 200),
        toggle("show_device", "Show playback device", False),
        num("device_size", "Device text size", 14, 6, 100),
        color("device_color", "Device text color", "#8a8a8a"),
        pct("device_opacity", "Device text opacity", 100),
    ]},
    {"id": "behavior", "title": "Behavior & animation", "fields": [
        num("poll_interval", "Spotify check interval", 2, 1, 30, 1, "s", hint="How often the server asks Spotify what's playing. Lower = snappier, but watch rate limits."),
        select("idle_mode", "When nothing is playing", "message", [("message", "Show a message"), ("last", "Keep the last song"), ("hide", "Hide the card")]),
        text("idle_text", "Idle message", "Nothing playing"),
        toggle("hide_when_paused", "Hide card while paused", False),
        pct("paused_opacity", "Card opacity while paused", 70),
        num("fade_duration", "Show/hide fade", 400, 0, 5000, 10, "ms"),
        select("track_animation", "Song change animation", "fade", [("fade", "Fade"), ("slide", "Slide up"), ("zoom", "Zoom"), ("none", "None")]),
        num("animation_duration", "Animation length", 500, 50, 3000, 10, "ms"),
    ]},
    {"id": "page", "title": "Page & custom CSS", "fields": [
        color("page_bg_color", "Page background", "#0a0a0a"),
        pct("page_bg_opacity", "Page background opacity", 100, hint="Set to 0 for a transparent page (OBS browser source, overlays)."),
        toggle("hide_cursor", "Hide mouse cursor", True),
        area("custom_css", "Custom CSS", "", "#card { ... }", hint="Applied on top of everything else. Target #card, .cover, .title, .artist, .album, .progress ..."),
    ]},
]

FIELDS = {f["key"]: f for g in GROUPS for f in g["fields"]}
DEFAULTS = {k: f["default"] for k, f in FIELDS.items()}

PRESETS = {
    "Default": {},
    "Glass": {
        "bg_mode": "solid", "bg_color": "#ffffff", "bg_opacity": 10, "backdrop_blur": 28,
        "border_color": "#ffffff", "border_opacity": 28, "shadow_opacity": 30, "show_logo": True,
        "logo_color": "#ffffff", "label_color": "#ffffff", "label_opacity": 80, "progress_fill_color": "#ffffff",
        "progress_track_opacity": 22, "page_bg_opacity": 0,
    },
    "Album blur": {
        "bg_mode": "album-blur", "bg_opacity": 100, "bg_album_blur": 55, "bg_album_brightness": 50,
        "progress_use_accent": True, "label_use_accent": True, "eq_use_accent": True,
        "artist_color": "#e6e6e6", "time_color": "#e6e6e6", "border_width": 0, "cover_size": 240,
    },
    "Neon": {
        "bg_color": "#0a0014", "bg_opacity": 96, "border_width": 2, "border_use_accent": True,
        "border_opacity": 100, "glow_enabled": True, "glow_size": 46, "glow_opacity": 65,
        "progress_use_accent": True, "label_use_accent": True, "eq_use_accent": True,
        "font_family": "mono", "title_uppercase": True, "title_letter_spacing": 1, "title_size": 32,
        "artist_uppercase": True, "artist_size": 18, "artist_letter_spacing": 2, "radius": 12, "cover_radius": 8,
        "progress_radius": 0, "progress_height": 4,
    },
    "Vinyl": {
        "bg_color": "#161210", "bg_opacity": 100, "cover_circle": True, "cover_spin": True, "cover_size": 250,
        "font_family": "serif", "title_color": "#f4e9d8", "artist_color": "#c9b79c", "time_color": "#c9b79c",
        "label_color": "#d9a441", "progress_fill_color": "#d9a441", "logo_color": "#d9a441",
        "progress_height": 3, "border_color": "#d9a441", "border_opacity": 25, "show_equalizer": False,
        "label_text": "On the turntable", "cover_border_width": 6, "cover_border_color": "#000000", "cover_border_opacity": 90,
    },
    "Minimal": {
        "bg_mode": "transparent", "shadow_enabled": False, "border_width": 0, "show_label": False,
        "show_equalizer": False, "show_logo": False, "show_progress": False, "cover_shadow": False,
        "title_size": 48, "artist_size": 28, "page_bg_opacity": 0, "card_padding": 0, "text_shadow": True,
        "text_shadow_opacity": 70, "text_shadow_blur": 14,
    },
    "Poster": {
        "layout": "vertical", "card_width": 440, "text_align": "center", "cover_size": 392, "cover_radius": 10,
        "title_size": 34, "artist_size": 22, "bg_mode": "gradient", "bg_use_accent": True, "bg_color": "#0d0d0d",
        "bg_opacity": 100, "progress_use_accent": True, "label_color": "#ffffff", "label_opacity": 70,
        "show_equalizer": False, "radius": 36, "card_padding": 24, "gap": 22,
    },
}


# ------------------------------------------------------------------- validation
def coerce(field: dict, value):
    """Return a cleaned value or raise ValueError."""
    kind = field["type"]
    if kind == "color":
        if isinstance(value, str) and HEX.match(value):
            return value.lower()
        raise ValueError("bad color")
    if kind == "number":
        if isinstance(value, bool):
            raise ValueError("bad number")
        v = float(value)
        if v != v:
            raise ValueError("bad number")
        v = min(max(v, field["min"]), field["max"])
        return int(round(v)) if float(field["step"]).is_integer() else round(v, 3)
    if kind == "toggle":
        if isinstance(value, bool):
            return value
        raise ValueError("bad toggle")
    if kind == "select":
        if str(value) in [o["value"] for o in field["options"]]:
            return str(value)
        raise ValueError("bad option")
    if kind in ("text", "textarea"):
        if isinstance(value, str):
            return value[: 20000 if kind == "textarea" else 200]
        raise ValueError("bad text")
    raise ValueError("unknown type")


def clean(data) -> dict:
    out = {}
    if not isinstance(data, dict):
        return out
    for key, value in data.items():
        field = FIELDS.get(key)
        if not field:
            continue
        try:
            out[key] = coerce(field, value)
        except (ValueError, TypeError):
            continue
    return out


# ------------------------------------------------------------------------ store
class SettingsStore:
    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._values = dict(DEFAULTS)
        self.version = int(time.time())
        try:
            self._values.update(clean(json.loads(self.path.read_text(encoding="utf-8"))))
        except (OSError, ValueError):
            pass

    def get(self) -> dict:
        with self._lock:
            return dict(self._values)

    def update(self, data: dict) -> dict:
        with self._lock:
            self._values.update(clean(data))
            return self._commit()

    def reset(self, keys=None) -> dict:
        with self._lock:
            for k in (keys or list(DEFAULTS)):
                if k in DEFAULTS:
                    self._values[k] = DEFAULTS[k]
            return self._commit()

    def replace(self, data: dict) -> dict:
        with self._lock:
            self._values = {**DEFAULTS, **clean(data)}
            return self._commit()

    def apply_preset(self, name: str) -> dict:
        if name not in PRESETS:
            raise KeyError(name)
        return self.replace(PRESETS[name])

    def _commit(self) -> dict:
        self.version += 1
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._values, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
        return dict(self._values)
