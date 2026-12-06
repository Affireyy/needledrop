(() => {
  "use strict";
  const params = new URLSearchParams(location.search);
  const DEMO = params.get("demo") || "off"; // off | fallback | always
  const $ = (s) => document.querySelector(s);

  const card = $("#card"), scaler = $("#scaler"), cover = $("#cover"), bgAlbum = $("#bg-album");
  const L = { title: $("#line-title"), artist: $("#line-artist"), album: $("#line-album") };
  const M = { title: L.title.firstElementChild, artist: L.artist.firstElementChild, album: L.album.firstElementChild };
  const labelRow = $("#label-row"), labelText = $("#label-text"), eq = $("#eq"), logo = $("#logo");
  const deviceEl = $("#device"), progress = $("#progress"), times = $("#times"), knob = $("#knob");
  const fill = $("#fill"), tCur = $("#t-cur"), tEnd = $("#t-end");
  const gfont = $("#gfont"), customCss = $("#custom-css");

  const FONTS = {
    system: 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
    rounded: 'ui-rounded, "SF Pro Rounded", "Nunito", "Varela Round", system-ui, sans-serif',
    serif: 'Georgia, "Times New Roman", serif',
    mono: 'ui-monospace, "SF Mono", Menlo, Consolas, monospace',
  };
  const POS = {
    "top-left": [0, 0], "top-center": [0, .5], "top-right": [0, 1],
    "center-left": [.5, 0], "center": [.5, .5], "center-right": [.5, 1],
    "bottom-left": [1, 0], "bottom-center": [1, .5], "bottom-right": [1, 1],
  };

  let S = null, settingsVersion = null, lastTrack = null;
  let shownKey = null, accent = "#1db954", loadedFont = "";
  let play = { progress: 0, duration: 0, playing: false, t0: performance.now() };

  // ------------------------------------------------------------- helpers
  const rgba = (hex, op) => {
    const n = parseInt(hex.slice(1), 16);
    return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${(op / 100).toFixed(3)})`;
  };
  const shade = (hex, f) => {
    const n = parseInt(hex.slice(1), 16);
    const c = (v) => Math.round(Math.min(255, Math.max(0, v * f))).toString(16).padStart(2, "0");
    return "#" + c((n >> 16) & 255) + c((n >> 8) & 255) + c(n & 255);
  };
  const fmt = (ms) => {
    const t = Math.max(0, Math.floor(ms / 1000)), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = t % 60;
    return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${m}:${String(s).padStart(2, "0")}`;
  };
  const setClass = (el, prefix, value, all) => {
    all.forEach((x) => el.classList.remove(prefix + x));
    el.classList.add(prefix + value);
  };

  // ---------------------------------------------------------- settings
  function loadFont(name) {
    if (name === loadedFont) return;
    loadedFont = name;
    const fam = encodeURIComponent(name).replace(/%20/g, "+");
    gfont.onerror = () => { // font may not have every weight: retry with defaults
      gfont.onerror = null;
      gfont.href = `https://fonts.googleapis.com/css2?family=${fam}&display=swap`;
    };
    gfont.href = `https://fonts.googleapis.com/css2?family=${fam}:wght@300;400;500;600;700;800;900&display=swap`;
  }

  function applySettings(s) {
    S = s;
    const root = document.documentElement.style;
    const v = (k, val) => root.setProperty("--" + k, val);
    const px = (n) => n + "px";

    v("page-bg", rgba(s.page_bg_color, s.page_bg_opacity));
    document.body.classList.toggle("nocursor", !!s.hide_cursor);
    customCss.textContent = s.custom_css || "";

    // layout
    v("card-w", px(s.card_width));
    v("card-h", s.card_height > 0 ? px(s.card_height) : "auto");
    v("pad", px(s.card_padding)); v("gap", px(s.gap)); v("radius", px(s.radius)); v("text-gap", px(s.text_gap));
    v("text-align", s.text_align);
    v("flex-align", { left: "flex-start", center: "center", right: "flex-end" }[s.text_align]);
    v("v-align", { top: "flex-start", center: "center", bottom: "flex-end" }[s.vertical_align]);
    setClass(card, "layout-", s.layout, ["horizontal", "horizontal-reverse", "vertical"]);
    setClass(card, "ov-", s.text_overflow, ["marquee", "ellipsis", "wrap"]);
    card.dataset.bg = s.bg_mode;

    // background extras
    v("bg-blur", px(s.bg_album_blur)); v("bg-bright", s.bg_album_brightness / 100);
    v("bg-album-op", s.bg_opacity / 100); v("backdrop", px(s.backdrop_blur));

    // animation / behavior
    v("fade", s.fade_duration + "ms"); v("anim", s.animation_duration + "ms");
    v("paused-op", s.paused_opacity / 100);

    // fonts
    let fam = FONTS[s.font_family] || FONTS.system;
    const g = (s.google_font || "").trim().replace(/["\\]/g, "");
    if (g) { loadFont(g); fam = `"${g}", ${fam}`; } else { loadedFont = ""; gfont.removeAttribute("href"); }
    v("font", fam);

    // text lines
    for (const k of ["title", "artist", "album"]) {
      v(k + "-size", px(s[k + "_size"])); v(k + "-weight", s[k + "_weight"]);
      v(k + "-color", rgba(s[k + "_color"], s[k + "_opacity"]));
      v(k + "-ls", px(s[k + "_letter_spacing"])); v(k + "-tt", s[k + "_uppercase"] ? "uppercase" : "none");
    }
    v("text-shadow", s.text_shadow ? `0 ${s.text_shadow_y}px ${s.text_shadow_blur}px ${rgba(s.text_shadow_color, s.text_shadow_opacity)}` : "none");

    // cover
    $("#cover-wrap").style.display = s.show_cover ? "" : "none";
    v("cover-size", px(s.cover_size));
    v("cover-radius", s.cover_circle ? "50%" : px(s.cover_radius));
    v("cover-op", s.cover_opacity / 100);
    v("cover-border", s.cover_border_width > 0 ? `${s.cover_border_width}px solid ${rgba(s.cover_border_color, s.cover_border_opacity)}` : "none");
    v("cover-shadow", s.cover_shadow ? `0 ${s.cover_shadow_y}px ${s.cover_shadow_blur}px ${rgba(s.cover_shadow_color, s.cover_shadow_opacity)}` : "none");
    v("spin", s.cover_spin_speed + "s");
    cover.classList.toggle("spin", !!s.cover_spin);

    // label / equalizer / logo / device
    labelRow.style.display = s.show_label || s.show_equalizer ? "" : "none";
    labelText.style.display = s.show_label ? "" : "none";
    labelText.textContent = s.label_text;
    v("label-size", px(s.label_size)); v("label-ls", px(s.label_letter_spacing));
    v("label-tt", s.label_uppercase ? "uppercase" : "none");
    eq.style.display = s.show_equalizer ? "" : "none"; v("eq-size", px(s.eq_size));
    logo.style.display = s.show_logo ? "" : "none";
    setClass(logo, "logo-", s.logo_position, ["top-right", "top-left", "bottom-right", "bottom-left"]);
    v("logo-size", px(s.logo_size)); v("logo-inset", px(s.logo_inset));
    v("logo-color", rgba(s.logo_color, s.logo_opacity));
    v("device-size", px(s.device_size)); v("device-color", rgba(s.device_color, s.device_opacity));

    // progress
    progress.style.display = s.show_progress ? "" : "none";
    v("prog-w", s.progress_width + "%"); v("prog-h", px(s.progress_height)); v("prog-r", px(s.progress_radius));
    v("prog-mt", px(s.progress_margin_top));
    v("prog-track", rgba(s.progress_track_color, s.progress_track_opacity));
    knob.style.display = s.show_knob ? "" : "none"; v("knob-size", px(s.knob_size)); v("knob-color", s.knob_color);
    times.style.display = s.show_time ? "" : "none";
    v("time-size", px(s.time_size)); v("time-color", rgba(s.time_color, s.time_opacity));

    applyDerived();
    clearMarquee();
    refit();
  }

  // Values that depend on the album color
  function applyDerived() {
    if (!S) return;
    const s = S, root = document.documentElement.style;
    const v = (k, val) => root.setProperty("--" + k, val);

    let bg = "none";
    if (s.bg_mode === "solid" || s.bg_mode === "album-blur") bg = rgba(s.bg_color, s.bg_opacity);
    else if (s.bg_mode === "gradient") {
      const end = s.bg_use_accent ? shade(accent, .5) : s.bg_color2;
      bg = `linear-gradient(${s.bg_gradient_angle}deg, ${rgba(s.bg_color, s.bg_opacity)}, ${rgba(end, s.bg_opacity)})`;
    }
    v("card-bg", bg);

    const bc = s.border_use_accent ? accent : s.border_color;
    v("border", s.border_width > 0 ? `${s.border_width}px ${s.border_style} ${rgba(bc, s.border_opacity)}` : "none");

    const sh = [];
    if (s.shadow_enabled) sh.push(`${s.shadow_x}px ${s.shadow_y}px ${s.shadow_blur}px ${s.shadow_spread}px ${rgba(s.shadow_color, s.shadow_opacity)}`);
    if (s.glow_enabled) sh.push(`0 0 ${s.glow_size}px ${rgba(accent, s.glow_opacity)}`);
    v("card-shadow", sh.length ? sh.join(", ") : "none");

    v("prog-fill", rgba(s.progress_use_accent ? accent : s.progress_fill_color, s.progress_fill_opacity));
    v("label-color", rgba(s.label_use_accent ? accent : s.label_color, s.label_opacity));
    v("eq-color", s.eq_use_accent ? accent : s.eq_color);
  }

  // -------------------------------------------------------------- scaling
  function fit() {
    if (!S) return;
    const cw = card.offsetWidth, ch = card.offsetHeight;
    if (!cw || !ch) return;
    const pad = S.viewport_padding;
    const aw = Math.max(1, innerWidth - 2 * pad), ah = Math.max(1, innerHeight - 2 * pad);
    let sc = 1;
    switch (S.scale_mode) {
      case "fit": sc = Math.min(aw / cw, ah / ch); break;
      case "shrink": sc = Math.min(1, aw / cw, ah / ch); break;
      case "fit-width": sc = aw / cw; break;
      case "fit-height": sc = ah / ch; break;
      default: sc = 1;
    }
    sc *= S.scale_multiplier / 100;
    const [py, px] = POS[S.position] || POS.center;
    const x = pad + (aw - cw * sc) * px + S.offset_x * sc;
    const y = pad + (ah - ch * sc) * py + S.offset_y * sc;
    scaler.style.transform = `translate(${x}px, ${y}px) scale(${sc})`;
  }
  function refit() {
    fit();
    if (!S) return;
    for (const k of ["title", "artist", "album"]) marquee(k);
  }
  function clearMarquee() { for (const k in M) M[k]._sig = null; }

  // -------------------------------------------------------------- marquee
  function marquee(k) {
    const line = L[k], m = M[k], text = m.dataset.text || "";
    const sig = [text, line.clientWidth, S.text_overflow, S.marquee_speed, S[k + "_size"], S[k + "_weight"],
      S[k + "_letter_spacing"], S[k + "_uppercase"], S.font_family, S.google_font, S.card_width, S.layout].join("|");
    if (m._sig === sig) return;
    m._sig = sig;
    m.style.animation = "none";
    m.textContent = text;
    if (S.text_overflow !== "marquee" || !text || line.style.display === "none") return;
    if (m.scrollWidth <= line.clientWidth + 1) return;
    const gap = "\u2003\u2003\u2003";
    m.textContent = text + gap;
    const unit = m.scrollWidth;
    m.textContent = text + gap + text + gap;
    m.style.setProperty("--dist", unit + "px");
    m.style.animation = `marq ${(unit / S.marquee_speed).toFixed(2)}s linear infinite`;
  }

  function setLine(k, text, force) {
    const m = M[k];
    L[k].style.display = (force || S["show_" + k]) && text ? "" : "none";
    if (m.dataset.text === text) return;
    m.dataset.text = text;
    m._sig = null;
    m.textContent = text;
  }

  // ---------------------------------------------------------- album color
  function extractAccent(img) {
    try {
      const n = 32, cv = document.createElement("canvas");
      cv.width = cv.height = n;
      const ctx = cv.getContext("2d", { willReadFrequently: true });
      ctx.drawImage(img, 0, 0, n, n);
      const d = ctx.getImageData(0, 0, n, n).data;
      let r = 0, g = 0, b = 0, w = 0;
      for (let i = 0; i < d.length; i += 4) {
        const R = d[i], G = d[i + 1], B = d[i + 2];
        const mx = Math.max(R, G, B), mn = Math.min(R, G, B);
        const sat = mx ? (mx - mn) / mx : 0, val = mx / 255;
        const wt = sat * sat * (0.25 + val) + 0.002;
        r += R * wt; g += G * wt; b += B * wt; w += wt;
      }
      r /= w; g /= w; b /= w;
      const mx = Math.max(r, g, b);
      const f = mx < 190 ? Math.min(3, 190 / Math.max(mx, 1)) : 1;
      const c = (x) => Math.round(Math.min(255, x * f)).toString(16).padStart(2, "0");
      return "#" + c(r) + c(g) + c(b);
    } catch (e) { return "#1db954"; }
  }

  function setCover(url) {
    if (!url) {
      cover.removeAttribute("src"); bgAlbum.style.backgroundImage = "none";
      accent = "#1db954"; applyDerived(); return;
    }
    const src = url.startsWith("data:") ? url : `/api/cover?url=${encodeURIComponent(url)}`;
    const img = new Image();
    img.onload = () => {
      cover.src = src;
      bgAlbum.style.backgroundImage = `url("${src}")`;
      accent = extractAccent(img);
      applyDerived();
    };
    img.src = src;
  }

  function animate() {
    if (S.track_animation === "none") return;
    for (const e of [$("#cover-wrap"), $("#info")]) {
      e.classList.remove("a-fade", "a-slide", "a-zoom");
      void e.offsetWidth;
      e.classList.add("a-" + S.track_animation);
    }
  }

  // --------------------------------------------------------------- render
  function renderTrack(t) {
    const key = (t.id || "") + "|" + t.title;
    const artists = S.show_all_artists ? t.artists.join(S.artist_separator) : (t.artists[0] || "");
    setLine("title", t.title);
    setLine("artist", artists);
    setLine("album", t.album || "");
    if (key !== shownKey) {
      shownKey = key;
      setCover(t.cover);
      animate();
    }
  }

  function demoState() {
    const dur = 214000;
    const svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 640 640'><defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='#ff5f6d'/><stop offset='1' stop-color='#4b1fa8'/></linearGradient></defs><rect width='640' height='640' fill='url(#g)'/><circle cx='320' cy='320' r='190' fill='none' stroke='#fff' stroke-opacity='.35' stroke-width='14'/><circle cx='320' cy='320' r='90' fill='#ffd36e'/></svg>";
    return {
      connected: true, active: true, is_playing: true, progress_ms: Date.now() % dur,
      fetched_at: 0, server_time: 0, device: "Living room speaker",
      track: { id: "demo", title: "Neon Skyline After Midnight", artists: ["The Midnight Owls", "Luna Park"],
        album: "Afterglow (Deluxe Edition)", duration_ms: dur, cover: "data:image/svg+xml;utf8," + encodeURIComponent(svg) },
    };
  }

  function onState(st) {
    const real = st.connected && st.active && st.track;
    const eff = DEMO === "always" || (DEMO === "fallback" && !real) ? demoState() : st;
    const live = eff.connected && eff.active && eff.track;
    card.classList.remove("idle");
    let visible = true;

    if (live) {
      lastTrack = eff.track;
      renderTrack(eff.track);
      play = {
        progress: eff.progress_ms + (eff.is_playing ? (eff.server_time - eff.fetched_at) * 1000 : 0),
        duration: eff.track.duration_ms || 0, playing: !!eff.is_playing, t0: performance.now(),
      };
      card.classList.toggle("paused", !eff.is_playing);
      const dev = eff.device || "";
      deviceEl.textContent = dev ? "Playing on " + dev : "";
      deviceEl.style.display = S.show_device && dev ? "" : "none";
      visible = eff.is_playing || !S.hide_when_paused;
    } else {
      play.playing = false;
      deviceEl.style.display = "none";
      if (S.idle_mode === "last" && lastTrack) {
        renderTrack(lastTrack);
        card.classList.add("paused");
      } else if (S.idle_mode === "message") {
        card.classList.add("idle", "paused");
        shownKey = "__idle";
        setLine("title", eff.connected ? S.idle_text : "Connect Spotify in the dashboard", true);
      } else {
        visible = false;
      }
    }
    card.classList.toggle("hidden", !visible);
    requestAnimationFrame(refit);
  }

  // ----------------------------------------------------------- main loops
  let lastCur = "", lastEnd = "";
  function tick() {
    if (S) {
      const dur = play.duration || 0;
      let cur = play.progress + (play.playing ? performance.now() - play.t0 : 0);
      cur = Math.max(0, Math.min(cur, dur));
      const pct = dur ? (cur / dur) * 100 : 0;
      fill.style.width = pct + "%";
      knob.style.left = pct + "%";
      const a = fmt(cur), b = S.show_remaining ? "-" + fmt(dur - cur) : fmt(dur);
      if (a !== lastCur) { tCur.textContent = a; lastCur = a; }
      if (b !== lastEnd) { tEnd.textContent = b; lastEnd = b; }
    }
    requestAnimationFrame(tick);
  }

  async function poll() {
    try {
      const st = await (await fetch("/api/state", { cache: "no-store" })).json();
      if (st.settings_version !== settingsVersion) {
        const s = await (await fetch("/api/settings", { cache: "no-store" })).json();
        settingsVersion = st.settings_version;
        applySettings(s);
        document.body.classList.add("ready");
      }
      if (S) onState(st);
    } catch (e) { /* server restarting or offline: keep what's on screen */ }
    setTimeout(poll, 1000);
  }

  new ResizeObserver(refit).observe(card);
  addEventListener("resize", refit);
  if (document.fonts) document.fonts.addEventListener("loadingdone", () => { clearMarquee(); refit(); });
  requestAnimationFrame(tick);
  poll();
})();
