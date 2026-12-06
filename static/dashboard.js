(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);

  function h(tag, attrs = {}, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === false || v == null) continue;
      if (k === "class") e.className = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const k of kids.flat()) e.append(k && k.nodeType ? k : document.createTextNode(k ?? ""));
    return e;
  }

  const cardBase = `${location.protocol}//${location.hostname}:${document.body.dataset.cardPort}`;
  let groups = [], presets = [], settings = {}, defaults = {};
  const fieldMap = {};   // key -> field schema
  const ctrls = {};      // key -> { set(value), row, group }
  const groupEls = {};   // id -> { details, badge, keys }

  async function api(path, method = "GET", body) {
    const r = await fetch(path, {
      method,
      headers: body !== undefined ? { "Content-Type": "application/json" } : {},
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || r.statusText);
    return data;
  }

  // ------------------------------------------------------------- saving
  const saveState = $("#save-state");
  let pending = {}, saveTimer = null, clearTimer = null;
  function say(text, cls) {
    saveState.textContent = text; saveState.className = "save-state " + (cls || "");
    clearTimeout(clearTimer);
    if (cls === "ok") clearTimer = setTimeout(() => say(""), 1800);
  }
  function queueSave(key, value) {
    pending[key] = value; say("Saving…");
    clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      const batch = pending; pending = {};
      try { await api("/api/settings", "PATCH", batch); say("Saved", "ok"); }
      catch (e) { say("Save failed", "err"); }
    }, 180);
  }
  function commit(key, value) {
    settings[key] = value;
    refreshRow(key);
    queueSave(key, value);
  }
  const modified = (k) => JSON.stringify(settings[k]) !== JSON.stringify(defaults[k]);
  function refreshRow(key) {
    const c = ctrls[key]; if (!c) return;
    c.row.classList.toggle("modified", modified(key));
    const g = groupEls[c.group];
    const n = g.keys.filter(modified).length;
    g.badge.textContent = n ? `${n} changed` : "";
  }

  // ----------------------------------------------------------- controls
  function build(f) {
    const key = f.key;
    if (f.type === "color") {
      const pick = h("input", { type: "color", "aria-label": f.label });
      const hex = h("input", { type: "text", class: "hex", maxlength: 7, spellcheck: "false", "aria-label": f.label + " hex" });
      pick.addEventListener("input", () => { hex.value = pick.value; commit(key, pick.value); });
      hex.addEventListener("change", () => {
        let v = hex.value.trim().toLowerCase();
        if (!v.startsWith("#")) v = "#" + v;
        if (/^#[0-9a-f]{3}$/.test(v)) v = "#" + [...v.slice(1)].map((c) => c + c).join("");
        if (/^#[0-9a-f]{6}$/.test(v)) { pick.value = v; hex.value = v; commit(key, v); }
        else hex.value = pick.value;
      });
      return { el: h("div", { class: "ctl" }, pick, hex), set: (v) => { pick.value = v; hex.value = v; } };
    }
    if (f.type === "number") {
      const range = h("input", { type: "range", min: f.min, max: f.max, step: f.step, "aria-label": f.label });
      const box = h("input", { type: "number", min: f.min, max: f.max, step: f.step, "aria-label": f.label + " value" });
      const sync = (v) => { range.value = v; box.value = v; };
      range.addEventListener("input", () => { box.value = range.value; commit(key, Number(range.value)); });
      box.addEventListener("change", () => {
        let v = Number(box.value); if (Number.isNaN(v)) v = defaults[key];
        v = Math.min(f.max, Math.max(f.min, v)); sync(v); commit(key, v);
      });
      return { el: h("div", { class: "ctl" }, range, box, h("span", { class: "unit" }, f.unit || "")), set: sync };
    }
    if (f.type === "toggle") {
      const cb = h("input", { type: "checkbox", "aria-label": f.label });
      cb.addEventListener("change", () => commit(key, cb.checked));
      return { el: h("div", { class: "ctl" }, h("label", { class: "switch" }, cb, h("span"))), set: (v) => { cb.checked = !!v; } };
    }
    if (f.type === "select") {
      const sel = h("select", { "aria-label": f.label }, f.options.map((o) => h("option", { value: o.value }, o.label)));
      sel.addEventListener("change", () => commit(key, sel.value));
      return { el: h("div", { class: "ctl" }, sel), set: (v) => { sel.value = v; } };
    }
    if (f.type === "textarea") {
      const ta = h("textarea", { placeholder: f.placeholder || "", spellcheck: "false", "aria-label": f.label });
      ta.addEventListener("input", () => commit(key, ta.value));
      return { el: h("div", { class: "ctl" }, ta), set: (v) => { ta.value = v; } };
    }
    const inp = h("input", { type: "text", placeholder: f.placeholder || "", "aria-label": f.label });
    inp.addEventListener("input", () => commit(key, inp.value));
    return { el: h("div", { class: "ctl" }, inp), set: (v) => { inp.value = v; } };
  }

  function renderGroups() {
    const root = $("#groups");
    root.replaceChildren();
    groups.forEach((g, i) => {
      const keys = g.fields.map((f) => f.key);
      const badge = h("span", { class: "badge" });
      const resetBtn = h("button", { type: "button", class: "group-reset", onclick: async (e) => {
        e.preventDefault();
        const next = await api("/api/settings/reset", "POST", { keys }); setAll(next); say("Saved", "ok");
      } }, "Reset section");
      const body = h("div", { class: "fields" });
      const details = h("details", { class: "group", open: i === 0 }, h("summary", {}, g.title, badge, h("span", { class: "spacer" }), resetBtn), body);
      groupEls[g.id] = { details, badge, keys };

      for (const f of g.fields) {
        fieldMap[f.key] = f;
        const c = build(f);
        const resetOne = h("button", { type: "button", class: "reset", title: "Reset to default", "aria-label": "Reset " + f.label,
          onclick: () => { c.set(defaults[f.key]); commit(f.key, defaults[f.key]); } }, "↺");
        const row = h("div", { class: "field", "data-search": (f.label + " " + f.key + " " + g.title + " " + (f.hint || "")).toLowerCase() },
          h("div", { class: "lbl" }, h("span", {}, f.label), f.hint ? h("span", { class: "hint" }, f.hint) : null), c.el, resetOne);
        ctrls[f.key] = { set: c.set, row, group: g.id };
        body.append(row);
      }
      root.append(details);
    });
  }

  function setAll(next) {
    settings = { ...next };
    for (const k in ctrls) { ctrls[k].set(settings[k]); refreshRow(k); }
  }

  // -------------------------------------------------------------- search
  $("#search").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    for (const id in groupEls) {
      const g = groupEls[id]; let any = false;
      for (const k of g.keys) {
        const hit = !q || ctrls[k].row.dataset.search.includes(q);
        ctrls[k].row.classList.toggle("hidden", !hit); any = any || hit;
      }
      g.details.hidden = !any;
      if (q && any) g.details.open = true;
    }
  });

  // ------------------------------------------------------ presets/backup
  function bindTools() {
    const sel = $("#preset");
    presets.forEach((p) => sel.append(h("option", { value: p }, p)));
    $("#apply-preset").addEventListener("click", async () => {
      setAll(await api("/api/preset", "POST", { name: sel.value })); say("Saved", "ok");
    });
    $("#reset-all").addEventListener("click", async () => {
      if (!confirm("Reset every setting to its default?")) return;
      setAll(await api("/api/settings/reset", "POST", {})); say("Saved", "ok");
    });
    $("#export").addEventListener("click", () => {
      const a = h("a", { href: URL.createObjectURL(new Blob([JSON.stringify(settings, null, 2)], { type: "application/json" })), download: "needledrop-settings.json" });
      a.click(); URL.revokeObjectURL(a.href);
    });
    $("#import").addEventListener("click", () => $("#import-file").click());
    $("#import-file").addEventListener("change", async (e) => {
      const file = e.target.files[0]; if (!file) return;
      try { setAll(await api("/api/settings/import", "POST", JSON.parse(await file.text()))); say("Imported", "ok"); }
      catch (err) { say("Import failed", "err"); }
      e.target.value = "";
    });
  }

  // ------------------------------------------------------------- preview
  const pv = $("#pv"), box = $("#pv-box"), stage = $("#pv-stage");
  function layoutPreview() {
    const [w, hgt] = $("#pv-size").value.split("x").map(Number);
    const availW = stage.clientWidth || 480;
    if (!w) {
      box.style.width = availW + "px"; box.style.height = Math.round(availW * 9 / 16) + "px";
      pv.style.width = "100%"; pv.style.height = "100%"; pv.style.transform = "none"; return;
    }
    const s = Math.min(availW / w, (innerHeight * 0.48) / hgt);
    box.style.width = Math.round(w * s) + "px"; box.style.height = Math.round(hgt * s) + "px";
    pv.style.width = w + "px"; pv.style.height = hgt + "px"; pv.style.transform = `scale(${s})`;
  }
  function loadPreview() {
    const url = `${cardBase}/?demo=${$("#pv-demo").value}`;
    pv.src = url;
    $("#card-url").textContent = `${cardBase}/`;
    $("#open-url").href = `${cardBase}/`;
  }
  $("#pv-size").addEventListener("change", layoutPreview);
  $("#pv-demo").addEventListener("change", loadPreview);
  addEventListener("resize", layoutPreview);
  $("#copy-url").addEventListener("click", async (e) => {
    try { await navigator.clipboard.writeText(`${cardBase}/`); e.target.textContent = "Copied"; }
    catch (err) { e.target.textContent = "Select & copy"; }
    setTimeout(() => (e.target.textContent = "Copy"), 1500);
  });

  // -------------------------------------------------------------- status
  async function refreshStatus() {
    try {
      const st = await api("/api/status");
      const conn = $("#conn"); conn.replaceChildren();
      if (st.connected) {
        conn.append(h("span", { class: "pill" }, h("span", { class: "dot on" }), "Spotify connected"),
          h("button", { type: "button", onclick: async () => { await api("/api/logout", "POST", {}); refreshStatus(); } }, "Disconnect"));
      } else {
        conn.append(h("span", { class: "pill" }, h("span", { class: "dot" }), "Not connected"),
          h("a", { class: "btn primary", href: "/login" }, "Connect Spotify"));
      }
      const np = $("#np"); np.replaceChildren();
      if (st.error) np.append(h("div", {}, "⚠ " + st.error));
      if (st.connected && st.track) {
        np.append(h("div", {}, st.is_playing ? "Now playing: " : "Paused: ", h("b", {}, st.track.title), " by " + st.track.artists.join(", ")));
      } else if (st.connected) np.append(h("div", {}, "Connected. Start playing something in Spotify and it will appear on the card."));
      else np.append(h("div", {}, "Connect your Spotify account to show real songs. The demo song is shown until then."));
    } catch (e) { /* ignore transient errors */ }
  }

  // ---------------------------------------------------------------- init
  async function init() {
    const err = new URLSearchParams(location.search).get("error");
    if (err) { const t = $("#toast"); t.textContent = err; t.hidden = false; history.replaceState({}, "", "/"); }
    const [schema, current] = await Promise.all([api("/api/schema"), api("/api/settings")]);
    groups = schema.groups; presets = schema.presets;
    groups.forEach((g) => g.fields.forEach((f) => { defaults[f.key] = f.default; }));
    renderGroups(); bindTools(); setAll(current);
    layoutPreview(); loadPreview();
    refreshStatus(); setInterval(refreshStatus, 2500);
  }
  init().catch((e) => { const t = $("#toast"); t.textContent = "Could not load the dashboard: " + e.message; t.hidden = false; });
})();
