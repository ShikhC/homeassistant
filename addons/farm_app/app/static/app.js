/* Farm Control Narrative PWA Frontend
 * - Dynamic 3-6h forecast atmospheric sky backdrop (WeatherFX)
 * - Compact expandable Weather & Rain-Skip strip
 * - Admin 'View As' role/tenant impersonation dropdown (server-enforced)
 * - Living surveyed Farm Map (humidity gradient when idle; bottom-to-top animated water fill when active)
 * - Litres & Time irrigation modes + Multi-zone Fertigation (kg / L) progress tracking
 */

const state = {
  user: null,
  farm: null,
  appVersion: "",
  activeTab: "now",
  activeSubtabs: {
    control: "run",
    charts: "water",
    settings: "crops"
  },
  pollTimer: null,
  viewAs: { mode: "self", role: "", userId: "" }, // Admin-only View-As selection
  viewAsOptions: [],
  showSubzones: false,
  planItems: [], // [{ zone, subzone: "both"|"a"|"b", water_mode, water_litres, water_minutes, fert_target }]
  plantSlots: new Set(["1a", "1b"]), // Multi-subzone crop block selection (~0.49 ac per slot)
  newUserZones: new Set([1, 2]),
  chartZones: new Set(), // empty Set = All allowed zones; otherwise multi-selected subset
  chartFertTypes: new Set(), // empty Set = All nutrient types; otherwise multi-selected subset
  chartSoilMetrics: new Set(["moisture", "temp", "ec"]),
  chartDays: 30,
  lastFertData: null,
  lastFertRecords: [],
  fertilisers: [],
  cropSchedules: [],
  scheduleLoaded: false,
  safetyLoaded: false,
  weatherExpanded: false
};

const ROLE_DESCRIPTIONS = {
  admin: "Full access: irrigation, fertigation, fault clearing, 7.5 hp kill switch, safety limits, zone sensors, schedule, fertiliser catalog, user management, View-As preview, and audit log.",
  controller: "Supervisor access: irrigation, fertigation, S2108 tagging, daily schedule & peak zone litres, all farm charts, and audit log.",
  caretaker: "Field operator access: run/stop irrigation (litres or time), fertigate & log fertiliser type/kg/L, S2108 soil spot-checks, and view all farm charts.",
  viewer: "Tenant / Spectator read-only view: weather sky, farm story, live water-fill & humidity map, and analytics strictly limited to assigned zones."
};

const WX_SVG_PATHS = {
  sunny: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  partlycloudy: '<path d="M12 2v2M4.93 4.93l1.41 1.41M20 12h2M19.07 4.93l-1.41 1.41M15.947 12.65a4 4 0 0 0-5.925-4.128"/><path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z"/>',
  cloudy: '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>',
  rain: '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M8 19v2M12 17v4M16 19v2"/>',
  storm: '<path d="M6 16.326A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 .5 8.973"/><path d="m13 12-3 5h4l-3 5"/>',
  fog: '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M4 19h16M7 22h10"/>',
  heat: '<path d="M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0Z"/>',
  clear_night: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  windy: '<path d="M17.7 7.7a2.5 2.5 0 1 1 1.8 4.3H2M9.6 4.6A2 2 0 1 1 11 8H2M12.6 19.4A2 2 0 1 0 14 16H2"/>'
};

function wxIconSvg(cond, size = 18) {
  const c = String(cond || "").toLowerCase();
  let key = "partlycloudy";
  if (c.includes("lightning") || c.includes("storm")) key = "storm";
  else if (c.includes("rain") || c.includes("pour")) key = "rain";
  else if (c.includes("fog") || c.includes("mist")) key = "fog";
  else if (c.includes("heat")) key = "heat";
  else if (c.includes("night")) key = "clear_night";
  else if (c.includes("wind")) key = "windy";
  else if (c === "sunny" || c === "clear") key = "sunny";
  else if (c === "cloudy") key = "cloudy";
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${WX_SVG_PATHS[key]}</svg>`;
}

// ---------- Helpers ----------

async function api(path, options = {}) {
  const hdrs = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.viewAs.mode === "user" && state.viewAs.userId) {
    hdrs["X-View-As-User-Id"] = String(state.viewAs.userId);
  } else if (state.viewAs.mode === "role" && state.viewAs.role) {
    hdrs["X-View-As-Role"] = state.viewAs.role;
    if (state.viewAs.role === "viewer") {
      hdrs["X-View-As-Zones"] = "1,2";
    }
  }
  const opts = {
    credentials: "same-origin",
    ...options,
    headers: hdrs
  };
  if (opts.body && typeof opts.body !== "string") {
    opts.body = JSON.stringify(opts.body);
  }
  const resp = await fetch(path, opts);
  let data = null;
  try {
    data = await resp.json();
  } catch (_) {}
  if (!resp.ok) {
    const msg = (data && data.detail) || `Request failed (${resp.status})`;
    if (resp.status === 401 && path !== "/api/auth/login") {
      showLogin();
    }
    throw new Error(msg);
  }
  return data;
}

let toastTimer = null;
function toast(msg, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.toggle("error", isError);
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 3200);
}

function fmt(val, digits = 1, fallback = "--") {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return fallback;
  return Number(val).toFixed(digits);
}

function byId(id) {
  return document.getElementById(id);
}

function sceneLabel(scene) {
  const map = {
    rain: "Rain expected",
    storm: "Thunderstorm expected",
    sunny: "Sunny & clear",
    partlycloudy: "Partly cloudy",
    cloudy: "Overcast clouds",
    fog: "Fog / mist",
    heat: "High heat",
    clear_night: "Clear night"
  };
  return map[scene] || scene;
}

// ---------- Auth, View-As & Shell ----------

function showLogin() {
  clearInterval(state.pollTimer);
  state.pollTimer = null;
  state.user = null;
  state.viewAs = { mode: "self", role: "", userId: "" };
  byId("app-shell").classList.add("hidden");
  byId("login-view").classList.remove("hidden");
}

async function enterApp(user) {
  state.user = user;
  state.scheduleLoaded = false;
  state.safetyLoaded = false;
  byId("login-view").classList.add("hidden");
  byId("app-shell").classList.remove("hidden");

  if (user.real_role === "admin") {
    await loadViewAsOptions();
  } else {
    byId("view-as-select").classList.add("hidden");
  }

  applyRoleVisibility();
  buildStaticChips();
  renderAccount();
  switchTab("now");

  await Promise.all([refreshStatus(), loadFertilisers()]);
  clearInterval(state.pollTimer);
  state.pollTimer = setInterval(refreshStatus, 4000);
}

async function loadViewAsOptions() {
  try {
    const data = await api("/api/auth/view-as-options");
    const sel = byId("view-as-select");
    const opts = [
      `<option value="self">View as: Admin (You)</option>`,
      `<option value="role:controller">View as: Controller</option>`,
      `<option value="role:caretaker">View as: Caretaker</option>`,
      `<option value="role:viewer">View as: Tenant/Viewer (Z1–Z2)</option>`
    ];
    (data.users || []).forEach((u) => {
      if (u.role === "admin") return;
      const zLbl = u.role === "viewer" ? ` Z${(u.allowed_zones || []).join(",Z")}` : "";
      opts.push(`<option value="user:${u.id}">User: ${escHtml(u.display_name)} (${escHtml(u.role)}${zLbl})</option>`);
    });
    sel.innerHTML = opts.join("");
    sel.classList.remove("hidden");
    // Restore current selection value
    if (state.viewAs.mode === "user") {
      sel.value = `user:${state.viewAs.userId}`;
    } else if (state.viewAs.mode === "role") {
      sel.value = `role:${state.viewAs.role}`;
    } else {
      sel.value = "self";
    }
  } catch (_) {}
}

async function applyViewAsSelection(val) {
  if (!val || val === "self") {
    state.viewAs = { mode: "self", role: "", userId: "" };
  } else if (val.startsWith("user:")) {
    state.viewAs = { mode: "user", role: "", userId: val.slice(5) };
  } else if (val.startsWith("role:")) {
    state.viewAs = { mode: "role", role: val.slice(5), userId: "" };
  }
  state.scheduleLoaded = false;
  state.safetyLoaded = false;
  const data = await api("/api/status");
  state.user = data.user;
  state.farm = data.farm;
  applyRoleVisibility();
  buildStaticChips();
  renderAccount();
  renderLiveStatus();
  if (state.activeTab === "charts") {
    await loadAnalytics();
  } else if (state.activeTab === "settings") {
    if (!["admin", "controller"].includes(state.user.role)) {
      switchTab("now");
    } else {
      await loadSettingsData();
    }
  } else if (state.activeTab === "control" && state.user.role === "viewer") {
    switchTab("now");
  }
}

function applyRoleVisibility() {
  const role = state.user.role;
  const pill = byId("role-pill");
  pill.textContent = role.toUpperCase();
  pill.className = `role-pill role-${role}`;

  // Impersonation banner for Admin
  const impBanner = byId("impersonate-banner");
  if (state.user.impersonating) {
    const zLbl = (state.user.allowed_zones || []).map((z) => `Z${z}`).join(", ");
    byId("impersonate-text").textContent = `Previewing as ${state.user.impersonated_label || role.toUpperCase()} (${zLbl})`;
    impBanner.classList.remove("hidden");
  } else {
    impBanner.classList.add("hidden");
  }

  document.querySelectorAll("[data-roles]").forEach((btn) => {
    const allowed = btn.getAttribute("data-roles").split(",");
    btn.classList.toggle("hidden", !allowed.includes(role));
  });

  // Home role-layered cards
  byId("card-schedule-story").classList.toggle("hidden", !["admin", "controller"].includes(role));
  byId("card-admin-hydraulics").classList.toggle("hidden", role !== "admin");

  // Settings sections
  const isAdmin = role === "admin";
  byId("sec-admin-preview").classList.toggle("hidden", !isAdmin);
  byId("sec-zone-sensors").classList.toggle("hidden", !isAdmin);
  byId("sec-admin-hw").classList.toggle("hidden", !isAdmin);
  byId("sec-safety").classList.toggle("hidden", !isAdmin);
  byId("sec-ferts").classList.toggle("hidden", !isAdmin);
  byId("sec-users").classList.toggle("hidden", !isAdmin);
  const delSchedBtn = byId("btn-delete-selected-schedule");
  if (delSchedBtn) delSchedBtn.classList.toggle("hidden", !isAdmin);
  byId("sec-crop-schedules").classList.toggle("hidden", !["admin", "controller"].includes(role));
  byId("sec-schedule").classList.toggle("hidden", !["admin", "controller"].includes(role));
  byId("sec-audit").classList.toggle("hidden", !["admin", "controller"].includes(role));

  // Ensure current active subtab in each tabbed section is visible for this role
  ["control", "charts", "settings"].forEach((t) => {
    const cur = state.activeSubtabs[t];
    const btn = document.querySelector(`.subtab-bar[data-subbar="${t}"] .subtab-btn[data-subtab="${cur}"]`);
    if (btn && btn.classList.contains("hidden")) {
      const firstVis = document.querySelector(`.subtab-bar[data-subbar="${t}"] .subtab-btn:not(.hidden)`);
      if (firstVis) state.activeSubtabs[t] = firstVis.getAttribute("data-subtab");
    }
    applySubtabVisibility(t);
  });
}

function applySubtabVisibility(tabName) {
  const sub = state.activeSubtabs[tabName];
  if (!sub) return;
  document.querySelectorAll(`.subpanel[data-subpanel-tab="${tabName}"]`).forEach((p) => {
    p.classList.toggle("hidden", p.getAttribute("data-subpanel") !== sub);
  });
  document.querySelectorAll(`.subtab-bar[data-subbar="${tabName}"] .subtab-btn`).forEach((b) => {
    const isAct = b.getAttribute("data-subtab") === sub;
    b.classList.toggle("active", isAct);
    if (isAct && state.activeTab === tabName && typeof b.scrollIntoView === "function") {
      b.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
    }
  });
  document.querySelectorAll(`#sidebar-nav .side-sublink[data-tab="${tabName}"]`).forEach((b) => {
    b.classList.toggle("active", state.activeTab === tabName && b.getAttribute("data-subtab") === sub);
  });
}

function switchTab(tabName, subtabName = null) {
  const sideBtn = document.querySelector(`#sidebar-nav .side-link[data-tab="${tabName}"]`);
  const sideGrp = sideBtn ? sideBtn.closest(".sidebar-group") : null;
  if ((sideBtn && sideBtn.classList.contains("hidden")) || (sideGrp && sideGrp.classList.contains("hidden"))) {
    tabName = "now";
    subtabName = null;
  }
  state.activeTab = tabName;
  if (subtabName && state.activeSubtabs[tabName] !== undefined) {
    const subBtn = document.querySelector(`.subtab-bar[data-subbar="${tabName}"] .subtab-btn[data-subtab="${subtabName}"]`);
    if (!subBtn || !subBtn.classList.contains("hidden")) {
      state.activeSubtabs[tabName] = subtabName;
    }
  }

  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
  const target = byId(`tab-${tabName}`);
  if (target) target.classList.remove("hidden");

  document.querySelectorAll("#sidebar-nav .side-link, #bottom-nav button").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-tab") === tabName);
  });
  ["control", "charts", "settings"].forEach((t) => applySubtabVisibility(t));

  if (tabName === "charts") {
    loadAnalytics();
  } else if (tabName === "settings") {
    loadSettingsData();
  }
}

function buildStaticChips() {
  const allowed = state.user.allowed_zones || [1, 2, 3, 4, 5, 6];
  if (state.planItems.length === 0 && allowed.length > 0) {
    state.planItems = [{ zone: allowed[0], subzone: "both", water_mode: "litres", water_litres: 1500, water_minutes: 10, fert_target: 3.0 }];
  } else {
    state.planItems = state.planItems.filter((it) => allowed.includes(it.zone));
  }
  state.chartZones = new Set();
  state.chartFertTypes = new Set();

  renderPlanBuilder();
  renderPlantSlotChips();
  renderToggleChips("nu-zone-chips", [1, 2, 3, 4, 5, 6], state.newUserZones);
  renderChartScopeChips();

  const schedWrap = byId("sched-zone-inputs");
  schedWrap.innerHTML = [1, 2, 3, 4, 5, 6]
    .map(
      (z) => `
      <div>
        <label class="field-label" for="sched-z-${z}">Zone ${z} (L)</label>
        <input id="sched-z-${z}" type="number" min="0" max="100000" step="500" value="18000" />
      </div>`
    )
    .join("");
}

function renderToggleChips(containerId, zones, selectedSet) {
  const el = byId(containerId);
  if (!el) return;
  el.innerHTML = zones
    .map(
      (z) =>
        `<button type="button" class="chip ${selectedSet.has(z) ? "selected" : ""}" data-z="${z}">Zone ${z}</button>`
    )
    .join("");
  el.querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const z = Number(btn.getAttribute("data-z"));
      if (selectedSet.has(z)) {
        selectedSet.delete(z);
      } else {
        selectedSet.add(z);
      }
      btn.classList.toggle("selected", selectedSet.has(z));
    });
  });
}

// ---------- Live Status, Weather Sky & Narrative Story ----------

async function refreshStatus() {
  if (!state.user) return;
  try {
    const data = await api("/api/status");
    state.user = data.user;
    state.farm = data.farm;
    if (data.version) {
      state.appVersion = data.version;
      renderVersionInfo();
    }
    renderLiveStatus();
  } catch (err) {
    byId("header-ha-status").textContent = "Offline / reconnecting...";
  }
}

function getAndroidApkVersion() {
  const m = String(navigator.userAgent || "").match(/FarmControlAPK\/([0-9.]+)/);
  return m ? m[1] : null;
}

function renderVersionInfo() {
  const webVer = state.appVersion ? `v${state.appVersion}` : "";
  const apkVer = getAndroidApkVersion();
  const full = apkVer
    ? `Web ${webVer || "live"} · Android APK v${apkVer}`
    : `Web ${webVer || "live"} · Browser`;
  const sideEl = byId("sidebar-version");
  if (sideEl) sideEl.textContent = webVer ? `Farm Control ${webVer}` : "Farm Control";
  const accEl = byId("acc-version");
  if (accEl) accEl.textContent = full;
}

function renderWeather(wx) {
  if (!wx) return;
  const scene = wx.sky_scene || "partlycloudy";
  if (window.WeatherFX) {
    window.WeatherFX.setScene(scene);
  }

  byId("wx-ico").innerHTML = wxIconSvg(wx.preview_override || wx.condition || scene, 19);
  byId("wx-temp").textContent = wx.temperature_c !== null && wx.temperature_c !== undefined ? `${fmt(wx.temperature_c, 1)}°C` : "--°C";
  byId("wx-hum").textContent = wx.humidity_pct !== null && wx.humidity_pct !== undefined ? `${Math.round(wx.humidity_pct)}%` : "--%";
  byId("wx-wind").textContent = wx.wind_kmh !== null && wx.wind_kmh !== undefined ? fmt(wx.wind_kmh, 0) : "--";

  const previewTag = wx.preview_override ? ` [Preview: ${wx.preview_override}]` : "";
  byId("wx-story").textContent = `Next 3–6 h: ${sceneLabel(scene)}${previewTag}`;

  const rainPill = byId("wx-rain-pill");
  const rain6 = Number(wx.rain_next_6h_mm || 0);
  const rainToday = Number(wx.rain_today_mm || 0);
  if (rain6 > 0 || rainToday > 0) {
    rainPill.textContent = `Rain ${rain6 > 0 ? rain6.toFixed(1) + " mm (6h)" : rainToday.toFixed(1) + " mm today"}`;
    rainPill.classList.remove("hidden");
  } else {
    rainPill.classList.add("hidden");
  }
  byId("wx-skip-pill").classList.toggle("hidden", !wx.rain_skip_active);

  // Hourly forecast slots
  const hourly = wx.hourly || [];
  byId("wx-hourly-row").innerHTML = hourly.length === 0
    ? `<div class="muted">Hourly forecast unavailable</div>`
    : hourly.map((h) => {
        const tm = String(h.datetime || "").slice(11, 16) || "--:--";
        const mm = Number(h.precipitation || 0);
        const prob = h.precipitation_probability !== undefined && h.precipitation_probability !== null ? `${Math.round(h.precipitation_probability)}%` : "";
        return `
          <div class="fc-slot">
            <div class="fc-time">${escHtml(tm)}</div>
            <div class="fc-ico">${wxIconSvg(h.condition, 18)}</div>
            <div class="fc-temp">${fmt(h.temperature, 0)}°</div>
            <div class="fc-rain">${mm > 0 ? mm.toFixed(1) + "mm" : prob || "dry"}</div>
          </div>`;
      }).join("");

  // Daily forecast slots
  const daily = wx.daily || [];
  byId("wx-daily-row").innerHTML = daily.length === 0
    ? `<div class="muted">Daily forecast unavailable</div>`
    : daily.map((d) => {
        const dtLbl = String(d.datetime || "").slice(5, 10);
        const mm = Number(d.precipitation || 0);
        return `
          <div class="fc-slot">
            <div class="fc-time">${escHtml(dtLbl)}</div>
            <div class="fc-ico">${wxIconSvg(d.condition, 18)}</div>
            <div class="fc-temp">${fmt(d.temperature, 0)}° / ${fmt(d.templow, 0)}°</div>
            <div class="fc-rain">${mm > 0 ? mm.toFixed(1) + "mm" : "0 mm"}</div>
          </div>`;
      }).join("");
}

function renderStoryHero(f) {
  const hero = byId("story-hero");
  const eyebrow = byId("story-eyebrow-text");
  const headline = byId("story-headline");
  const sub = byId("story-sub");
  const listEl = byId("run-zone-list");
  const stopBtn = byId("btn-stop-all");
  const previewActions = byId("story-preview-actions");

  const hasFault = f.fault && f.fault !== "none" && f.fault !== "unknown";
  const activeRun = f.active_run || null;
  const canControl = ["admin", "controller", "caretaker"].includes(state.user.role);

  hero.classList.remove("active-run", "active-fert", "state-fault");
  previewActions.classList.toggle("hidden", !(activeRun && activeRun.is_preview && state.user.real_role === "admin"));

  if (hasFault) {
    hero.classList.add("state-fault");
    eyebrow.textContent = "ATTENTION — FAULT LATCHED";
    headline.textContent = `Irrigation paused: ${f.fault}`;
    sub.textContent = state.user.role === "admin"
      ? "Inspect pump-room hydraulics before clearing the fault."
      : "An Admin must inspect the pump room and clear this fault.";
    listEl.classList.add("hidden");
    stopBtn.classList.add("hidden");
    return;
  }

  if (activeRun && activeRun.zones && activeRun.zones.length > 0) {
    const isFert = Boolean(activeRun.has_fertigation);
    hero.classList.add(isFert ? "active-fert" : "active-run");

    const fmtZTag = (z) => `Z${z.zone}${z.subzone && z.subzone !== "both" ? z.subzone : ""}`;
    const doneZs = activeRun.zones.filter((z) => z.status === "done").map(fmtZTag);
    const runZs = activeRun.zones.filter((z) => z.status === "in_progress");
    const queuedZs = activeRun.zones.filter((z) => z.status === "queued").map(fmtZTag);
    const unit = activeRun.fert_unit || "kg";

    eyebrow.textContent = activeRun.is_preview
      ? "PREVIEW SIMULATION (NO RELAYS SWITCHED)"
      : isFert
        ? `FERTIGATION ACTIVE · ${activeRun.fertiliser_type.toUpperCase()}`
        : "IRRIGATION ACTIVE";

    if (isFert) {
      const totalF = Number(activeRun.total_fert_target || 0);
      const runSummary = runZs.length > 0
        ? (runZs[0].fert_target > 0
            ? `${fmtZTag(runZs[0])} in progress (${fmt(runZs[0].fert_done, 1)} / ${fmt(runZs[0].fert_target, 1)} ${unit})`
            : `${fmtZTag(runZs[0])} watering (${Math.round(runZs[0].progress_pct || 0)}%)`)
        : "Finishing dose";
      headline.textContent = `${activeRun.fertiliser_type} (${fmt(totalF, 1)} ${unit} total) · ${runSummary}`;
      const parts = [];
      if (doneZs.length) parts.push(`Done: ${doneZs.join(", ")}`);
      if (queuedZs.length) parts.push(`Queued: ${queuedZs.join(", ")}`);
      parts.push(`Overall ${Math.round(activeRun.overall_progress_pct || 0)}% · ETA ~${fmt(activeRun.eta_min, 0)} min`);
      sub.textContent = parts.join(" · ");
    } else {
      const targetStr = activeRun.mode === "time"
        ? `${fmt(activeRun.zones.reduce((a, z) => a + Number(z.time_done_min || 0), 0), 1)} / ${fmt(activeRun.zones.reduce((a, z) => a + Number(z.time_target_min || 0), 0), 0)} min`
        : `${Math.round(activeRun.total_water_done_l || 0).toLocaleString()} / ${Math.round(activeRun.total_water_target_l || 0).toLocaleString()} L`;
      const activeNames = runZs.map(fmtZTag).join(", ") || "Zones";
      headline.textContent = `Watering ${activeNames} — ${targetStr} (${Math.round(activeRun.overall_progress_pct || 0)}%)`;
      const parts = [];
      if (doneZs.length) parts.push(`Completed: ${doneZs.join(", ")}`);
      if (queuedZs.length) parts.push(`Queued: ${queuedZs.join(", ")}`);
      parts.push(`ETA ~${fmt(activeRun.eta_min, 0)} min`);
      sub.textContent = parts.join(" · ");
    }

    // Per-zone / per-subzone progress rows
    listEl.innerHTML = activeRun.zones.map((z) => {
      const pct = Math.max(0, Math.min(100, Number(z.progress_pct || 0)));
      const zoneHasFert = Boolean(isFert && Number(z.fert_target || 0) > 0);
      const badgeCls = z.status === "done" ? "ok" : z.status === "in_progress" ? "info" : "";
      const statusLbl = z.status === "done" ? "Done ✓" : z.status === "in_progress" ? "In Progress" : "Queued";
      const barCls = z.status === "done" ? "done" : z.status === "queued" ? "queued" : zoneHasFert ? "fert" : "water";
      const subSuffix = z.subzone && z.subzone !== "both" ? `${z.subzone} (0.2 ha)` : " (whole · 0.4 ha)";

      const zMode = z.water_mode || activeRun.mode || "litres";
      const waterLbl = zMode === "time"
        ? `Time: ${fmt(z.time_done_min, 1)} / ${fmt(z.time_target_min, 0)} min`
        : `Water: ${Math.round(z.water_done_l || 0).toLocaleString()} / ${Math.round(z.water_target_l || 0).toLocaleString()} L`;

      const fertLbl = zoneHasFert
        ? `<strong>${escHtml(activeRun.fertiliser_type)}: ${fmt(z.fert_done, 1)} / ${fmt(z.fert_target, 1)} ${escHtml(z.fert_unit || unit)}</strong>`
        : (isFert ? `<span class="muted">Water only</span>` : "");

      return `
        <div class="run-zone-row rz-${escHtml(z.status)}">
          <div class="rz-top">
            <strong>Zone ${z.zone}${escHtml(subSuffix)}</strong>
            <span class="status-pill ${badgeCls}">${statusLbl} · ${Math.round(pct)}%</span>
          </div>
          <div class="rz-bar-track">
            <div class="rz-bar-fill ${barCls}" style="width:${pct.toFixed(1)}%"></div>
          </div>
          <div class="rz-detail">
            <span>${waterLbl}</span>
            <span>${fertLbl || (z.status === "in_progress" ? `~${fmt(z.eta_min, 0)} min left` : "")}</span>
          </div>
        </div>`;
    }).join("");
    listEl.classList.remove("hidden");
    stopBtn.classList.toggle("hidden", !(canControl && !activeRun.is_preview));
    return;
  }

  // IDLE NARRATIVE STORY
  listEl.classList.add("hidden");
  stopBtn.classList.add("hidden");
  const zSoil = f.zone_soil || {};
  const zEntries = Object.values(zSoil).filter((z) => z.moisture_pct !== null && z.moisture_pct !== undefined);
  let driest = null;
  zEntries.forEach((z) => {
    if (!driest || z.moisture_pct < driest.moisture_pct) driest = z;
  });

  const scopeWord = state.user.role === "viewer" ? "Your assigned zones are" : "Farm is";
  eyebrow.textContent = "IRRIGATION IDLE · LIVE SOIL HUMIDITY MAP";
  if (driest && driest.moisture_pct < (driest.dry_pct || 22)) {
    headline.textContent = `${scopeWord} resting — Zone ${driest.zone} is driest at ${Math.round(driest.moisture_pct)}%`;
  } else if (f.farm_avg_moisture_pct !== null && f.farm_avg_moisture_pct !== undefined) {
    headline.textContent = `${scopeWord} resting — Soil moisture averaging ${Math.round(f.farm_avg_moisture_pct)}%`;
  } else {
    headline.textContent = `${scopeWord} idle and ready`;
  }

  const subParts = [];
  if (f.weather && f.weather.rain_skip_active) {
    subParts.push("Today's auto-run skipped for forecast rain");
  }
  if (f.last_run) {
    const lz = (f.last_run.zones || []).map((z) => `Z${z.zone}`).join(", ");
    if (lz) subParts.push(`Last run: ${lz} (${Math.round(f.last_run.total_water_done_l || 0).toLocaleString()} L)`);
  }
  if (f.water_today_m3 !== null && f.water_today_m3 !== undefined && state.user.role !== "viewer") {
    subParts.push(`Water today: ${fmt(f.water_today_m3, 2)} m³`);
  }
  sub.textContent = subParts.join(" · ") || "Tap any zone on the map to inspect moisture, soil EC, and history.";
}

function renderLiveStatus() {
  const f = state.farm;
  if (!f) return;

  const badge = byId("mode-badge");
  if (f.mode === "ha" && f.ha_connected) {
    badge.textContent = "HA LIVE";
    badge.classList.add("live");
    byId("header-ha-status").textContent = "Connected to Home Assistant";
  } else if (f.mode === "ha") {
    badge.textContent = "HA OFFLINE";
    badge.classList.remove("live");
    byId("header-ha-status").textContent = f.ha_error || "Reconnecting to HA...";
  } else {
    badge.textContent = "DEMO";
    badge.classList.remove("live");
    byId("header-ha-status").textContent = "Demo Mode";
  }

  renderWeather(f.weather);
  renderStoryHero(f);

  // Fault banner
  const hasFault = f.fault && f.fault !== "none" && f.fault !== "unknown";
  const fb = byId("fault-banner");
  fb.classList.toggle("hidden", !hasFault);
  if (hasFault) {
    byId("fault-text").textContent = f.fault;
    byId("btn-clear-fault-top").classList.toggle("hidden", state.user.role !== "admin");
  }

  // Living Surveyed Farm Map
  const zCount = (state.user.allowed_zones || []).length;
  byId("map-subtitle").textContent = state.user.role === "viewer"
    ? `Showing your ${zCount} assigned zone${zCount === 1 ? "" : "s"}`
    : (f.active_run ? "Active cycle · moving water fill" : "Soil humidity gradient · tap a zone");

  renderFarmMap(
    byId("farm-map-container"),
    f,
    state.user,
    (z, sub) => openZoneDrawer(z, sub),
    () => openPumpRoomDrawer(),
    state.showSubzones
  );

  renderCropAdvisor(f.crop_advisor);

  // Schedule story (Controller & Admin)
  if (f.schedule && ["admin", "controller"].includes(state.user.role)) {
    const s = f.schedule;
    const tStr = String(s.start_time || "05:30").slice(0, 5);
    byId("schedule-story-text").textContent = s.enabled
      ? (s.skipped_today
          ? `Daily schedule (${tStr}) was auto-skipped today because forecast rain exceeded ${fmt(s.rain_skip_mm, 0)} mm. Season factor: ${fmt(s.season_factor, 2)}.`
          : `Daily schedule ON at ${tStr} · Today's scaled target: ${Math.round(f.daily_target_l || 0).toLocaleString()} L (season factor ${fmt(s.season_factor, 2)}, rain skip ≥ ${fmt(s.rain_skip_mm, 0)} mm).`)
      : `Daily automatic schedule is currently OFF. Season factor: ${fmt(s.season_factor, 2)}.`;
  }

  // Admin Hydraulics card
  if (state.user.role === "admin") {
    byId("m-p1").textContent = fmt(f.p1_bar, 2);
    byId("m-p2").textContent = fmt(f.p2_bar, 2);
    byId("m-dp").textContent = fmt(f.filter_dp_bar, 2);
    byId("m-flow").textContent = fmt(f.flow_m3h, 1);
    byId("m-tank").textContent = fmt(f.tank_kg, 1);
    byId("live-water-today").textContent = fmt(f.water_today_m3, 2, "0.00");

    const pills = [
      { label: f.grid_ok ? "3-Phase OK" : "3-Phase LOST", cls: f.grid_ok ? "ok" : "bad" },
      { label: f.auto_sel ? "Selector AUTO" : "Selector MANUAL/OFF", cls: f.auto_sel ? "ok" : "warn" },
      { label: f.pump_running ? "Pump RUNNING" : "Pump OFF", cls: f.pump_running ? "ok" : "" },
      { label: f.kill_switch_allowed ? "7.5 hp Allowed" : "7.5 hp KILLED", cls: f.kill_switch_allowed ? "ok" : "bad" },
      { label: f.tripped ? "Overload / E-Stop TRIP" : "No Trip", cls: f.tripped ? "bad" : "ok" },
      { label: f.filter_needs_cleaning ? "Filter Clean Needed" : "Filter OK", cls: f.filter_needs_cleaning ? "warn" : "ok" }
    ];
    byId("hw-pills").innerHTML = pills
      .map((p) => `<span class="status-pill ${p.cls}">${escHtml(p.label)}</span>`)
      .join("");
  }

  // Sync schedule & safety form defaults once
  if (f.schedule && !state.scheduleLoaded) {
    byId("sched-enabled").value = String(Boolean(f.schedule.enabled));
    byId("sched-time").value = String(f.schedule.start_time || "05:30:00").slice(0, 5);
    byId("sched-rain").value = f.schedule.rain_skip_mm ?? 10;
    for (let z = 1; z <= 6; z++) {
      const inp = byId(`sched-z-${z}`);
      if (inp && f.schedule.peak_litres && f.schedule.peak_litres[String(z)] !== undefined) {
        inp.value = f.schedule.peak_litres[String(z)];
      }
    }
    state.scheduleLoaded = true;
  }
  if (f.safety && !state.safetyLoaded) {
    byId("safe-zones").value = f.safety.zones_at_once ?? 2;
    byId("safe-overp").value = f.safety.overpressure_trip_bar ?? 3.2;
    byId("safe-lowp").value = f.safety.burst_low_pressure_bar ?? 0.5;
    byId("safe-noflow").value = f.safety.no_flow_trip_s ?? 20;
    byId("safe-resume").value = f.safety.resume_delay_s ?? 180;
    byId("safe-fallback").value = f.safety.fallback_litres ?? 2000;
    state.safetyLoaded = true;
  }
}

// ---------- Contextual Zone & Pump Room Bottom Sheets ----------

function openZoneDrawer(z, sub = "both") {
  const f = state.farm;
  if (!f) return;
  const zs = (f.zone_soil || {})[String(z)] || {};
  const live = (f.zones || {})[String(z)] || {};
  const activeRun = f.active_run || null;
  const rz = activeRun && activeRun.zones
    ? activeRun.zones.find((item) => Number(item.zone) === z && (item.subzone === sub || item.subzone === "both"))
    : null;

  const subTag = sub && sub !== "both" ? `${sub} (~0.49 ac)` : " (~0.97 ac)";
  const cropTitle = sub === "a"
    ? (zs.crop_a || "Unplanted")
    : sub === "b"
      ? (zs.crop_b || "Unplanted")
      : (zs.crop || "Unplanted");
  byId("drawer-title").textContent = `${zs.label || "Zone " + z}${subTag} · ${cropTitle}`;

  let srcDesc = "Farm Average (no zone sensor override)";
  if (zs.source === "zone_sensor") {
    srcDesc = `Dedicated HA Sensor (${zs.soil_sensor_entity})`;
  } else if (zs.is_override) {
    srcDesc = `${String(zs.source || "S2108").toUpperCase()} reading (${fmt(zs.age_hours, 1)}h ago · overrides farm avg)`;
  }

  let runBlock = "";
  if (rz) {
    const fStr = activeRun.has_fertigation && rz.fert_target > 0
      ? `<p style="margin:6px 0 0"><strong>${escHtml(activeRun.fertiliser_type)}:</strong> ${fmt(rz.fert_done, 1)} / ${fmt(rz.fert_target, 1)} ${escHtml(rz.fert_unit || "kg")}</p>`
      : "";
    runBlock = `
      <div class="metric-box" style="margin-bottom:10px;border-color:rgba(56,189,248,0.5)">
        <div class="metric-label">Current Cycle · ${escHtml(rz.status.replace("_", " "))}</div>
        <div class="metric-val">${Math.round(rz.progress_pct || 0)}% <span class="metric-unit">(${Math.round(rz.water_done_l || 0)} / ${Math.round(rz.water_target_l || 0)} L)</span></div>
        ${fStr}
      </div>`;
  }

  const lf = zs.last_fertigation;
  const lfText = lf
    ? `${escHtml(lf.fertiliser_type)} (${fmt(lf.actual_kg ?? lf.target_kg, 1)} ${escHtml(lf.unit || "kg")}) on ${escHtml(String(lf.ts || "").slice(0, 10))}`
    : "None logged yet";

  // Check if this zone/subzone has an active crop planting & next fertigation due
  const adv = f.crop_advisor || {};
  const zPlantings = (adv.plantings || []).filter((p) => Number(p.zone) === z && (sub === "both" || p.subzone === "both" || p.subzone === sub));
  const zNextItems = (adv.items || []).filter((it) => Number(it.zone) === z && (sub === "both" || it.subzone === "both" || it.subzone === sub));
  let cropBlock = "";
  if (zPlantings.length > 0) {
    const p = zPlantings[0];
    const nextIt = zNextItems[0];
    const nextDesc = nextIt
      ? (nextIt.fertiliser_type
          ? `Next due (${nextIt.due_in_days <= 0 ? "NOW" : "in " + nextIt.due_in_days + "d"}): ${escHtml(nextIt.fertiliser_type)} ${nextIt.dose} ${escHtml(nextIt.unit)}`
          : `Stage guidance: Water only (${Math.round(nextIt.water_litres)} L)`)
      : "No upcoming fertigation";
    cropBlock = `
      <div class="metric-box" style="margin-bottom:10px;border-color:rgba(16,185,129,0.45)">
        <div class="metric-label">Crop Cycle · Day ${p.das} / ${p.total_days}</div>
        <div style="font-weight:800;margin-top:2px">${escHtml(p.crop_name)}${p.variety ? " (" + escHtml(p.variety) + ")" : ""}</div>
        <div class="muted" style="font-size:0.78rem">Stage: <strong>${escHtml(p.current_stage)}</strong> · Sown ${escHtml(p.sow_date)}</div>
        <div class="muted" style="font-size:0.78rem;margin-top:3px">${nextDesc}</div>
      </div>`;
  }

  const canControl = ["admin", "controller", "caretaker"].includes(state.user.role);
  const actionsHtml = canControl
    ? `
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:14px">
        <button type="button" class="btn btn-primary btn-sm" id="drw-go-irrigate">Irrigate Z${z}</button>
        <button type="button" class="btn btn-accent btn-sm" id="drw-go-fertigate">Fertigate Z${z}</button>
        <button type="button" class="btn btn-ghost btn-sm" id="drw-go-spot">Log S2108 Z${z}</button>
      </div>`
    : `<p class="muted" style="margin-top:12px">Read-only Tenant / Spectator view.</p>`;

  byId("drawer-body").innerHTML = `
    ${runBlock}
    ${cropBlock}
    <div class="grid-2">
      <div class="metric-box">
        <div class="metric-label">Soil Humidity</div>
        <div class="metric-val">${zs.moisture_pct !== null && zs.moisture_pct !== undefined ? fmt(zs.moisture_pct, 1) : "--"}<span class="metric-unit">%</span></div>
      </div>
      <div class="metric-box">
        <div class="metric-label">Water Today</div>
        <div class="metric-val">${Math.round(zs.water_today_l || 0).toLocaleString()}<span class="metric-unit">L</span></div>
      </div>
      <div class="metric-box">
        <div class="metric-label">Soil Temp / EC</div>
        <div class="metric-val">${fmt(zs.temp_c, 1)}°C <span class="metric-unit">· ${fmt(zs.ec_ds_m, 2)} dS/m</span></div>
      </div>
      <div class="metric-box">
        <div class="metric-label">Valve / Owed</div>
        <div class="metric-val">${live.valve ? "OPEN" : "Closed"} <span class="metric-unit">· ${Math.round(live.owed_l || 0)} L</span></div>
      </div>
    </div>
    <p class="muted" style="margin:10px 0 4px"><strong>Humidity source:</strong> ${escHtml(srcDesc)}</p>
    <p class="muted" style="margin:4px 0"><strong>Last fertigation:</strong> ${lfText}</p>
    ${actionsHtml}
  `;

  byId("drawer-backdrop").classList.remove("hidden");

  if (canControl) {
    byId("drw-go-irrigate").addEventListener("click", () => {
      closeDrawer();
      addZoneToPlan(z, false, sub);
      switchTab("control", "run");
    });
    byId("drw-go-fertigate").addEventListener("click", () => {
      closeDrawer();
      addZoneToPlan(z, true, sub);
      switchTab("control", "run");
    });
    byId("drw-go-spot").addEventListener("click", () => {
      closeDrawer();
      byId("spot-zone").value = String(z);
      switchTab("control", "soil");
    });
  }
}

function openPumpRoomDrawer() {
  const f = state.farm;
  if (!f || state.user.role !== "admin") return;
  byId("drawer-title").textContent = "Pump Room & Hydraulics (Admin)";
  byId("drawer-body").innerHTML = `
    <div class="grid-2">
      <div class="metric-box"><div class="metric-label">P1 Before Filter</div><div class="metric-val">${fmt(f.p1_bar, 2)} <span class="metric-unit">bar</span></div></div>
      <div class="metric-box"><div class="metric-label">P2 After Filter</div><div class="metric-val">${fmt(f.p2_bar, 2)} <span class="metric-unit">bar</span></div></div>
      <div class="metric-box"><div class="metric-label">Filter ΔP</div><div class="metric-val">${fmt(f.filter_dp_bar, 2)} <span class="metric-unit">bar</span></div></div>
      <div class="metric-box"><div class="metric-label">Flow Rate</div><div class="metric-val">${fmt(f.flow_m3h, 1)} <span class="metric-unit">m³/h</span></div></div>
    </div>
    <p class="muted" style="margin:10px 0"><strong>Last event:</strong> ${escHtml(f.last_event || "--")} · <strong>Fault:</strong> ${escHtml(f.fault || "none")}</p>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
      <button type="button" class="btn btn-danger btn-sm" id="drw-stop">STOP ALL</button>
      <button type="button" class="btn btn-accent btn-sm" id="drw-clear-fault">Clear Fault</button>
      <button type="button" class="btn btn-ghost btn-sm" id="drw-kill-toggle">${f.kill_switch_allowed ? "Kill 7.5 hp Pump" : "Allow 7.5 hp Pump"}</button>
    </div>
  `;
  byId("drawer-backdrop").classList.remove("hidden");

  byId("drw-stop").addEventListener("click", async () => {
    try { await api("/api/control/stop", { method: "POST" }); toast("STOP ALL sent"); closeDrawer(); await refreshStatus(); } catch (e) { toast(e.message, true); }
  });
  byId("drw-clear-fault").addEventListener("click", async () => {
    try { await api("/api/control/clear-fault", { method: "POST" }); toast("Fault cleared"); closeDrawer(); await refreshStatus(); } catch (e) { toast(e.message, true); }
  });
  byId("drw-kill-toggle").addEventListener("click", async () => {
    const next = !f.kill_switch_allowed;
    if (!next && !window.confirm("Lock OFF the 7.5 hp pump kill switch?")) return;
    try { await api("/api/control/kill-switch", { method: "POST", body: { allowed: next } }); toast(next ? "7.5 hp pump ALLOWED" : "7.5 hp pump KILLED"); closeDrawer(); await refreshStatus(); } catch (e) { toast(e.message, true); }
  });
}

function closeDrawer() {
  byId("drawer-backdrop").classList.add("hidden");
}

// ---------- Fertilisers & Per-Zone Run Builder ----------

async function loadFertilisers() {
  try {
    const data = await api("/api/fertilisers");
    state.fertilisers = data.fertilisers || [];
    const sel = byId("plan-fert-select");
    const prev = sel.value || "";
    const opts = [`<option value="" data-unit="kg">None (Water only)</option>`];
    state.fertilisers.forEach((f) => {
      opts.push(
        `<option value="${escHtml(f.name)}" data-unit="${escHtml(f.default_unit || "kg")}">${escHtml(f.name)} (${escHtml(f.default_unit || "kg")})${f.description ? " — " + escHtml(f.description) : ""}</option>`
      );
    });
    sel.innerHTML = opts.join("");
    if (prev) sel.value = prev;
    syncSelectedFertUnit();
    renderPlanBuilder();
  } catch (err) {
    toast(err.message, true);
  }
}

function syncSelectedFertUnit() {
  const sel = byId("plan-fert-select");
  const hasFert = Boolean(sel && sel.value);
  byId("plan-fert-unit-wrap").classList.toggle("hidden", !hasFert);
  byId("plan-fert-cap-wrap").classList.toggle("hidden", !hasFert);
  const opt = sel && sel.options[sel.selectedIndex];
  if (hasFert && opt) {
    byId("plan-fert-unit").value = opt.getAttribute("data-unit") || "kg";
  }
}

function addZoneToPlan(z, wantFert = false, sub = "both") {
  if (wantFert && !byId("plan-fert-select").value && state.fertilisers.length > 0) {
    byId("plan-fert-select").value = state.fertilisers[0].name;
    syncSelectedFertUnit();
  }
  const cleanSub = sub === "a" || sub === "b" ? sub : "both";
  // Avoid overlap on the same zone
  const existing = state.planItems.find((it) => it.zone === z && (it.subzone === cleanSub || it.subzone === "both" || cleanSub === "both"));
  if (!existing) {
    const first = state.planItems[0];
    state.planItems.push({
      zone: z,
      subzone: cleanSub,
      water_mode: first ? first.water_mode : "litres",
      water_litres: cleanSub === "both" ? (first ? first.water_litres : 1500) : 750,
      water_minutes: first ? first.water_minutes : 10,
      fert_target: wantFert ? (first && first.fert_target > 0 ? first.fert_target : 3.0) : (byId("plan-fert-select").value ? 3.0 : 0)
    });
  }
  renderPlanBuilder();
}

function renderPlanBuilder() {
  if (!state.user) return;
  const allowed = state.user.allowed_zones || [1, 2, 3, 4, 5, 6];
  const addedZones = new Set(state.planItems.map((it) => it.zone));
  const ftype = byId("plan-fert-select") ? byId("plan-fert-select").value : "";
  const unit = byId("plan-fert-unit") ? byId("plan-fert-unit").value : "kg";
  const zSoil = (state.farm && state.farm.zone_soil) || {};

  // + Add Zone chips
  const chipsEl = byId("plan-add-zone-chips");
  if (chipsEl) {
    chipsEl.innerHTML = allowed
      .map((z) => {
        const added = addedZones.has(z);
        return `<button type="button" class="chip ${added ? "selected-green" : ""}" data-plan-add="${z}">${added ? "✓ Z" + z : "+ Z" + z}</button>`;
      })
      .join("");
    chipsEl.querySelectorAll("[data-plan-add]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const z = Number(btn.getAttribute("data-plan-add"));
        if (addedZones.has(z)) {
          state.planItems = state.planItems.filter((it) => it.zone !== z);
          renderPlanBuilder();
        } else {
          addZoneToPlan(z, Boolean(ftype), "both");
        }
      });
    });
  }

  // Per-zone / per-subzone requirement cards
  const rowsEl = byId("plan-rows-container");
  if (!rowsEl) return;
  if (state.planItems.length === 0) {
    rowsEl.innerHTML = `<div class="muted" style="padding:10px 4px">Tap <strong>+ Z1</strong> .. <strong>+ Z6</strong> above to add zones to this run.</div>`;
  } else {
    rowsEl.innerHTML = state.planItems
      .map((it, idx) => {
        const zs = zSoil[String(it.zone)] || {};
        const mInfo = zs.moisture_pct !== null && zs.moisture_pct !== undefined ? ` · ${Math.round(zs.moisture_pct)}% soil` : "";
        const cropInfo = zs.crop ? ` · ${escHtml(zs.crop)}` : "";
        const isTime = it.water_mode === "time";
        const sub = it.subzone || "both";
        const areaTag = sub === "both" ? "0.4 ha" : "0.2 ha";
        const hasSibling = state.planItems.some((o, i) => i !== idx && o.zone === it.zone);
        const otherSub = sub === "a" ? "b" : "a";
        const splitBtnHtml = sub === "both"
          ? `<button type="button" class="btn btn-ghost btn-sm" data-plan-split="${idx}">Split a/b</button>`
          : (!hasSibling ? `<button type="button" class="btn btn-ghost btn-sm" data-plan-add-sibling="${idx}">+ Add Z${it.zone}${otherSub}</button>` : "");
        return `
          <div class="plan-row-card" data-idx="${idx}">
            <div class="plan-row-head">
              <div><strong>Zone ${it.zone}${sub === "both" ? "" : sub}</strong> <span class="tag">${areaTag}</span><span class="muted">${cropInfo}${mInfo}</span></div>
              <div style="display:flex;gap:6px">
                ${splitBtnHtml}
                <button type="button" class="btn btn-ghost btn-sm" data-plan-rm-idx="${idx}">Remove</button>
              </div>
            </div>
            <div class="plan-row-grid">
              <div>
                <label class="field-label" style="margin-top:0">Valves</label>
                <select data-plan-field="subzone" data-idx="${idx}" ${hasSibling ? "disabled" : ""}>
                  <option value="both" ${sub === "both" ? "selected" : ""}>Whole Zone (a+b)</option>
                  <option value="a" ${sub === "a" ? "selected" : ""}>Subzone ${it.zone}a (0.2 ha)</option>
                  <option value="b" ${sub === "b" ? "selected" : ""}>Subzone ${it.zone}b (0.2 ha)</option>
                </select>
              </div>
              <div>
                <label class="field-label" style="margin-top:0">Water Mode</label>
                <select data-plan-field="water_mode" data-idx="${idx}">
                  <option value="litres" ${!isTime ? "selected" : ""}>By Litres (L)</option>
                  <option value="time" ${isTime ? "selected" : ""}>By Time (min)</option>
                </select>
              </div>
              <div>
                <label class="field-label" style="margin-top:0">${isTime ? "Duration (min)" : "Water (L)"}</label>
                <input type="number" min="1" max="${isTime ? 360 : 50000}" step="${isTime ? 1 : 100}"
                       value="${isTime ? it.water_minutes : it.water_litres}"
                       data-plan-field="${isTime ? "water_minutes" : "water_litres"}" data-idx="${idx}" />
              </div>
              ${
                ftype
                  ? `<div>
                      <label class="field-label" style="margin-top:0">${escHtml(ftype)} (${escHtml(unit)}, 0=water)</label>
                      <input type="number" min="0" max="500" step="0.1" value="${it.fert_target}"
                             data-plan-field="fert_target" data-idx="${idx}" />
                    </div>`
                  : ""
              }
            </div>
          </div>`;
      })
      .join("");

    rowsEl.querySelectorAll("[data-plan-rm-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-plan-rm-idx"));
        state.planItems.splice(idx, 1);
        renderPlanBuilder();
      });
    });

    rowsEl.querySelectorAll("[data-plan-split]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-plan-split"));
        const orig = state.planItems[idx];
        if (!orig) return;
        const halfL = Math.max(100, Math.round((orig.water_litres || 1000) / 2));
        const halfF = Number(((orig.fert_target || 0) / 2).toFixed(1));
        state.planItems.splice(
          idx,
          1,
          { ...orig, subzone: "a", water_litres: halfL, fert_target: halfF },
          { ...orig, subzone: "b", water_litres: halfL, fert_target: halfF }
        );
        renderPlanBuilder();
      });
    });

    rowsEl.querySelectorAll("[data-plan-add-sibling]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-plan-add-sibling"));
        const orig = state.planItems[idx];
        if (!orig) return;
        const otherSub = orig.subzone === "a" ? "b" : "a";
        state.planItems.splice(idx + 1, 0, { ...orig, subzone: otherSub });
        renderPlanBuilder();
      });
    });

    rowsEl.querySelectorAll("[data-plan-field]").forEach((inp) => {
      inp.addEventListener("change", () => {
        const idx = Number(inp.getAttribute("data-idx"));
        const field = inp.getAttribute("data-plan-field");
        const item = state.planItems[idx];
        if (!item) return;
        if (field === "water_mode" || field === "subzone") {
          item[field] = inp.value;
          renderPlanBuilder();
        } else {
          item[field] = Number(inp.value || 0);
          updatePlanSummary();
        }
      });
    });
  }
  updatePlanSummary();
}

function updatePlanSummary() {
  const bar = byId("plan-summary-bar");
  if (!bar) return;
  if (state.planItems.length === 0) {
    bar.textContent = "Add at least one zone above to build a run.";
    return;
  }
  const ftype = byId("plan-fert-select").value;
  const unit = byId("plan-fert-unit").value;
  let estWaterL = 0;
  let totalFert = 0;
  const parts = state.planItems.map((it) => {
    const sub = it.subzone || "both";
    const baseFlow = (state.farm && state.farm.zones && state.farm.zones[String(it.zone)] && state.farm.zones[String(it.zone)].expected_flow_m3h) || 21.8;
    const effFlow = baseFlow * (sub === "both" ? 1.0 : 0.5);
    const wl = it.water_mode === "time" ? Math.round((it.water_minutes / 60) * effFlow * 1000) : Math.round(it.water_litres || 0);
    estWaterL += wl;
    const ft = ftype ? Number(it.fert_target || 0) : 0;
    totalFert += ft;
    return `Z${it.zone}${sub === "both" ? "" : sub} (${it.water_mode === "time" ? it.water_minutes + "m" : wl + "L"}${ft > 0 ? "+" + ft + unit : ""})`;
  });
  const fertSummary = ftype ? ` · ${totalFert.toFixed(1)} ${unit} ${ftype}` : " · Water only";
  bar.textContent = `${state.planItems.length} item${state.planItems.length > 1 ? "s" : ""}: ${parts.join(", ")} — Total ~${estWaterL.toLocaleString()} L${fertSummary}`;
}

// ---------- Analytics (Multi-Select Zones, Nutrients & Soil Metrics) ----------

function renderChartScopeChips() {
  const allowed = (state.user && state.user.allowed_zones) || [1, 2, 3, 4, 5, 6];
  const scopeEl = byId("chart-scope-chips");
  if (!scopeEl) return;
  const isAll = state.chartZones.size === 0 || state.chartZones.size === allowed.length;
  const btns = [`<button type="button" class="chip ${isAll ? "selected-green" : ""}" data-zone="all">All Zones</button>`];
  allowed.forEach((z) => {
    const active = !isAll && state.chartZones.has(z);
    btns.push(`<button type="button" class="chip ${active ? "selected-green" : ""}" data-zone="${z}">Z${z}</button>`);
  });
  scopeEl.innerHTML = btns.join("");
  scopeEl.querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const val = btn.getAttribute("data-zone");
      if (val === "all") {
        state.chartZones.clear();
      } else {
        const z = Number(val);
        if (state.chartZones.has(z)) {
          state.chartZones.delete(z);
        } else {
          state.chartZones.add(z);
        }
        if (state.chartZones.size === allowed.length) {
          state.chartZones.clear();
        }
      }
      renderChartScopeChips();
      loadAnalytics();
    });
  });
}

function renderFertTypeChips() {
  const wrap = byId("chart-fert-type-chips");
  if (!wrap || !state.lastFertData) return;
  const allTypes = Object.keys(state.lastFertData.by_type || {});
  if (allTypes.length === 0) {
    wrap.innerHTML = `<span class="muted">No nutrients recorded in this period.</span>`;
    return;
  }
  const isAll = state.chartFertTypes.size === 0 || state.chartFertTypes.size === allTypes.length;
  const btns = [`<button type="button" class="chip ${isAll ? "selected-green" : ""}" data-ft="all">All Nutrients</button>`];
  allTypes.forEach((t) => {
    const active = !isAll && state.chartFertTypes.has(t);
    btns.push(`<button type="button" class="chip ${active ? "selected-green" : ""}" data-ft="${escHtml(t)}">${escHtml(t)}</button>`);
  });
  wrap.innerHTML = btns.join("");
  wrap.querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ft = btn.getAttribute("data-ft");
      if (ft === "all") {
        state.chartFertTypes.clear();
      } else {
        if (state.chartFertTypes.has(ft)) state.chartFertTypes.delete(ft);
        else state.chartFertTypes.add(ft);
        if (state.chartFertTypes.size === allTypes.length) state.chartFertTypes.clear();
      }
      renderFertTypeChips();
      renderFertChart(byId("chart-fert"), byId("fert-type-breakdown"), state.lastFertData, state.chartFertTypes);
      renderFertLedger();
    });
  });
}

function applySoilMetricVisibility() {
  byId("card-soil-moisture").classList.toggle("hidden", !state.chartSoilMetrics.has("moisture"));
  byId("card-soil-temp").classList.toggle("hidden", !state.chartSoilMetrics.has("temp"));
  byId("card-soil-ec").classList.toggle("hidden", !state.chartSoilMetrics.has("ec"));
}

async function loadAnalytics() {
  const qs = new URLSearchParams({ days: String(state.chartDays) });
  if (state.chartZones.size > 0) {
    qs.set("zones", Array.from(state.chartZones).sort((a, b) => a - b).join(","));
  }
  try {
    const data = await api(`/api/analytics/summary?${qs.toString()}`);
    const w = data.water;
    const f = data.fertigation;
    const s = data.soil;

    byId("kpi-water").textContent = Math.round(w.total_litres || 0).toLocaleString();
    byId("kpi-fert").textContent = fmt(f.total_kg, 2, "0.00");
    byId("kpi-fert-runs").textContent = String((f.records || []).length);

    const zoneKeys = Object.keys(w.per_zone_totals || {}).sort((a, b) => Number(a) - Number(b));
    renderWaterBarChart(byId("chart-water"), w.days || [], zoneKeys);

    const maxZ = Math.max(1, ...zoneKeys.map((zk) => Number(w.per_zone_totals[zk] || 0)));
    byId("water-zone-breakdown").innerHTML = zoneKeys
      .map((zk) => {
        const val = Number(w.per_zone_totals[zk] || 0);
        const pct = Math.min(100, (val / maxZ) * 100);
        return `
          <div class="bar-row">
            <span>Zone ${zk}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${pct.toFixed(1)}%;background:${ZONE_COLORS[zk] || "#60a5fa"}"></div></div>
            <strong class="num" style="text-align:right">${Math.round(val).toLocaleString()} L</strong>
          </div>`;
      })
      .join("");

    state.lastFertData = f;
    state.lastFertRecords = f.records || [];
    // Prune any previously selected fertiliser type no longer present
    const presentTypes = new Set(Object.keys(f.by_type || {}));
    state.chartFertTypes.forEach((t) => { if (!presentTypes.has(t)) state.chartFertTypes.delete(t); });
    renderFertTypeChips();
    renderFertChart(byId("chart-fert"), byId("fert-type-breakdown"), f, state.chartFertTypes);
    renderFertLedger();

    applySoilMetricVisibility();
    renderSoilLineChart(byId("chart-soil-moisture"), s.series, "moisture_pct", "%", "No soil moisture readings in this range.");
    renderSoilLineChart(byId("chart-soil-temp"), s.series, "temp_c", "°C", "No soil temperature readings in this range.");
    renderSoilLineChart(byId("chart-soil-ec"), s.series, "ec_ds_m", "dS/m", "No soil EC readings in this range.");

    const latest = s.latest_per_zone || {};
    const lKeys = Object.keys(latest).sort((a, b) => Number(a) - Number(b));
    byId("soil-latest-body").innerHTML =
      lKeys.length === 0
        ? `<tr><td colspan="7" class="muted">No soil readings yet.</td></tr>`
        : lKeys
            .map((zk) => {
              const r = latest[zk];
              const zLbl = zk === "0" ? "MS01 Indicator" : `Zone ${zk}`;
              return `
                <tr>
                  <td><strong>${zLbl}</strong></td>
                  <td><span class="tag">${escHtml(r.source)}</span></td>
                  <td>${fmt(r.moisture_pct, 1)} %</td>
                  <td>${fmt(r.temp_c, 1)} °C</td>
                  <td>${fmt(r.ec_ds_m, 2)}</td>
                  <td>${fmt(r.pore_ec_ds_m, 2)}</td>
                  <td class="muted">${escHtml((r.ts || "").slice(0, 16).replace("T", " "))}</td>
                </tr>`;
            })
            .join("");
  } catch (err) {
    toast(err.message, true);
  }
}

function renderFertLedger() {
  const q = (byId("fert-search").value || "").trim().toLowerCase();
  const rows = state.lastFertRecords.filter((r) => {
    if (state.chartFertTypes.size > 0 && !state.chartFertTypes.has(r.fertiliser_type)) {
      return false;
    }
    if (!q) return true;
    const hay = `${r.fertiliser_type} ${r.triggered_by} ${r.source} ${r.notes} ${(r.subzones || r.zones || []).map((z) => "z" + z).join(" ")}`.toLowerCase();
    return hay.includes(q);
  });
  const tbody = byId("fert-ledger-body");
  if (rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted">No matching fertigation records.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows
    .map((r) => {
      const subTags = r.subzones && r.subzones.length ? r.subzones : (r.zones || []).map((z) => String(z));
      const zStr = subTags.map((z) => `Z${z}`).join(", ");
      const unit = r.unit || "kg";
      const act = r.actual_kg !== null && r.actual_kg !== undefined ? `${fmt(r.actual_kg, 2)} ${unit}` : "pending";
      const srcCls = r.source === "tough" ? "tag-tough" : "tag-app";
      return `
        <tr>
          <td style="white-space:nowrap">${escHtml((r.ts || "").slice(0, 16).replace("T", " "))}</td>
          <td><strong>${escHtml(zStr)}</strong></td>
          <td>${escHtml(r.fertiliser_type)}</td>
          <td>${fmt(r.target_kg, 2)} ${escHtml(unit)} / <strong>${escHtml(act)}</strong></td>
          <td>${escHtml(r.triggered_by)}</td>
          <td><span class="tag ${srcCls}">${escHtml(r.source)}</span></td>
          <td class="muted">${escHtml(r.notes || "")}</td>
        </tr>`;
    })
    .join("");
}

// ---------- Crop Fertigation Advisor & Schedule Manager ----------

function renderCropAdvisor(advisor) {
  const card = byId("card-crop-advisor");
  if (!card) return;
  const plantings = (advisor && advisor.plantings) || [];
  const recRuns = (advisor && advisor.recommended_runs) || [];
  const items = (advisor && advisor.items) || [];
  const canEdit = ["admin", "controller"].includes(state.user.role);
  const canRun = ["admin", "controller", "caretaker"].includes(state.user.role);

  if (plantings.length === 0) {
    if (canEdit) {
      card.classList.remove("hidden");
      byId("advisor-subtitle").textContent = "No crops tagged yet";
      byId("advisor-recommended-list").innerHTML = `
        <div class="muted">
          Tag a zone or subzone with <strong>Watermelon — Open Field (Moradabad Zaid)</strong> (or upload your own CSV) in <strong>Settings → Crop Fertigation Schedules</strong> to get daily fertigation suggestions.
        </div>`;
      byId("advisor-upcoming-list").innerHTML = "";
    } else {
      card.classList.add("hidden");
    }
    return;
  }

  card.classList.remove("hidden");
  byId("advisor-subtitle").textContent = `${plantings.length} active crop cycle${plantings.length > 1 ? "s" : ""}`;

  const recEl = byId("advisor-recommended-list");
  if (recRuns.length === 0) {
    recEl.innerHTML = `<div class="muted">All tagged crops are up to date for the next 2 days.</div>`;
  } else {
    recEl.innerHTML = recRuns
      .map((g, idx) => {
        const dueCls = g.status === "overdue" ? "due-overdue" : g.status === "due_today" ? "due-today" : "";
        const pillCls = g.status === "overdue" ? "warn" : g.status === "due_today" ? "ok" : "info";
        const dueLbl = g.earliest_due_in_days < 0
          ? `Overdue (${Math.abs(g.earliest_due_in_days)}d)`
          : g.earliest_due_in_days === 0
            ? "Due Today"
            : `In ${g.earliest_due_in_days}d`;
        const title = g.fertiliser_type
          ? `${g.fertiliser_type} — ${fmt(g.total_dose, 2)} ${g.unit}`
          : `Water-Only Ripening Taper (${Math.round(g.total_water_litres).toLocaleString()} L)`;
        const zLines = g.zones
          .map((z) => {
            const dosePart = z.fertiliser_type ? `<strong>${z.dose} ${escHtml(z.unit)}</strong> + ` : "";
            return `${escHtml(z.zone_tag)} (Day ${z.das} · ${escHtml(z.stage_name)}: ${dosePart}${Math.round(z.water_litres).toLocaleString()} L)`;
          })
          .join(" · ");
        return `
          <div class="advisor-card ${dueCls}">
            <div class="advisor-card-top">
              <strong>${escHtml(title)}</strong>
              <span class="status-pill ${pillCls}">${dueLbl}</span>
            </div>
            <div class="advisor-zones-line">${zLines}</div>
            ${
              canRun
                ? `<button type="button" class="btn btn-primary btn-sm" style="margin-top:6px" data-load-rec="${idx}">Load into Run Builder →</button>`
                : ""
            }
          </div>`;
      })
      .join("");

    if (canRun) {
      recEl.querySelectorAll("[data-load-rec]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const g = recRuns[Number(btn.getAttribute("data-load-rec"))];
          if (!g) return;
          loadRecommendedRunIntoBuilder(g);
        });
      });
    }
  }

  // Later upcoming items (> 2 days out)
  const later = items.filter((it) => it.due_in_days > 2).slice(0, 6);
  byId("advisor-upcoming-list").innerHTML = later.length === 0
    ? ""
    : `<strong>Coming up later:</strong> ` + later
        .map((it) => `${escHtml(it.zone_tag)} in ${it.due_in_days}d (${escHtml(it.fertiliser_type || "Water only")} ${it.dose > 0 ? it.dose + it.unit : ""})`)
        .join(" · ");
}

function loadRecommendedRunIntoBuilder(group) {
  const fSel = byId("plan-fert-select");
  if (group.fertiliser_type) {
    // Ensure option exists or select it
    fSel.value = group.fertiliser_type;
    if (fSel.value !== group.fertiliser_type) {
      const opt = document.createElement("option");
      opt.value = group.fertiliser_type;
      opt.textContent = group.fertiliser_type;
      opt.setAttribute("data-unit", group.unit || "kg");
      fSel.appendChild(opt);
      fSel.value = group.fertiliser_type;
    }
    syncSelectedFertUnit();
    byId("plan-fert-unit").value = group.unit || "kg";
  } else {
    fSel.value = "";
    syncSelectedFertUnit();
  }

  state.planItems = group.zones.map((z) => ({
    zone: Number(z.zone),
    subzone: z.subzone || "both",
    water_mode: "litres",
    water_litres: Math.max(100, Math.round(Number(z.water_litres || 1500))),
    water_minutes: 10,
    fert_target: Number(z.dose || 0)
  }));
  const stages = [...new Set(group.zones.map((z) => `${z.zone_tag} Day ${z.das} (${z.stage_name})`))].join("; ");
  byId("plan-notes-input").value = `Crop advisor: ${stages}`.slice(0, 290);
  renderPlanBuilder();
  switchTab("control", "run");
  toast("Loaded recommended cycle into Run Builder — review & tap Start");
}

function renderPlantSlotChips() {
  const wrap = byId("plant-slot-chips");
  const bar = byId("plant-area-summary");
  if (!wrap) return;
  const allowed = (state.user && state.user.allowed_zones) || [1, 2, 3, 4, 5, 6];
  const btns = [];
  allowed.forEach((z) => {
    const hasA = state.plantSlots.has(`${z}a`);
    const hasB = state.plantSlots.has(`${z}b`);
    btns.push(`<button type="button" class="chip ${hasA ? "selected-green" : ""}" data-pslot="${z}a">Z${z}a</button>`);
    btns.push(`<button type="button" class="chip ${hasB ? "selected-green" : ""}" data-pslot="${z}b">Z${z}b</button>`);
  });
  wrap.innerHTML = btns.join("");
  wrap.querySelectorAll("[data-pslot]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const slot = btn.getAttribute("data-pslot");
      if (state.plantSlots.has(slot)) state.plantSlots.delete(slot);
      else state.plantSlots.add(slot);
      renderPlantSlotChips();
    });
  });

  if (!bar) return;
  if (state.plantSlots.size === 0) {
    bar.textContent = "Select one or more subzones above (each subzone ≈ 0.49 ac / 0.20 ha).";
    return;
  }
  const ordered = Array.from(state.plantSlots).sort();
  const totalHa = ordered.length * 0.1965;
  const totalAc = totalHa * 2.47105;
  bar.textContent = `Selected: ${ordered.map((s) => "Z" + s).join(", ")} — ${totalAc.toFixed(2)} acres (${totalHa.toFixed(2)} ha · ${ordered.length} valve${ordered.length > 1 ? "s" : ""})`;
}

async function loadCropSchedulesAndPlantings() {
  try {
    const [sData, advData] = await Promise.all([
      api("/api/crops/schedules"),
      api("/api/crops/suggestions")
    ]);
    state.cropSchedules = sData.schedules || [];
    const opts = state.cropSchedules
      .map((s) => `<option value="${s.id}">${escHtml(s.name)} (${(s.steps || []).length} steps)</option>`)
      .join("");
    byId("plant-schedule").innerHTML = opts;
    byId("view-schedule-select").innerHTML = opts;
    if (!byId("plant-sow-date").value) {
      byId("plant-sow-date").value = new Date().toISOString().slice(0, 10);
    }
    renderPlantSlotChips();
    renderSelectedScheduleSteps();

    const plantings = advData.plantings || [];
    // Compute total planted acreage per crop
    const cropTotals = {};
    plantings.forEach((p) => {
      const cShort = (p.crop_name || "").split("—")[0].trim() + (p.variety ? ` (${p.variety})` : "");
      const ac = Number(p.area_ha || 0.393) * 2.47105;
      if (!cropTotals[cShort]) cropTotals[cShort] = { ac: 0, tags: [] };
      cropTotals[cShort].ac += ac;
      cropTotals[cShort].tags.push(`Z${p.zone}${p.subzone === "both" ? "" : p.subzone}`);
    });
    const sumEl = byId("plantings-acreage-summary");
    if (sumEl) {
      const entries = Object.entries(cropTotals);
      sumEl.innerHTML = entries.length === 0
        ? ""
        : entries
            .map(([cname, info]) => `<span class="status-pill ok">${escHtml(cname)}: ${info.ac.toFixed(2)} ac (${escHtml(info.tags.join(", "))})</span>`)
            .join("");
    }

    byId("plantings-table-body").innerHTML = plantings.length === 0
      ? `<tr><td colspan="5" class="muted">No crop blocks tagged yet. Select subzones above (e.g. Z1a + Z1b + Z2a for ~1.5 acres) and tap + Tag Selected Block.</td></tr>`
      : plantings
          .map((p) => {
            const ac = (Number(p.area_ha || 0.393) * 2.47105).toFixed(2);
            const zTag = `Z${p.zone}${p.subzone === "both" ? "" : p.subzone}`;
            return `
              <tr>
                <td><strong>${escHtml(zTag)}</strong><div class="muted">${ac} ac (${Number(p.area_ha || 0.393).toFixed(2)} ha)</div></td>
                <td>${escHtml(p.crop_name)}${p.variety ? `<div class="muted">${escHtml(p.variety)}</div>` : ""}</td>
                <td>${escHtml(p.sow_date)}</td>
                <td><strong>Day ${p.das}</strong> / ${p.total_days}<div class="muted">${escHtml(p.current_stage)}</div></td>
                <td><button type="button" class="btn btn-ghost btn-sm" data-clear-planting="${p.id}">Clear</button></td>
              </tr>`;
          })
          .join("");

    byId("plantings-table-body").querySelectorAll("[data-clear-planting]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const pid = Number(btn.getAttribute("data-clear-planting"));
        try {
          await api(`/api/crops/plantings/${pid}`, { method: "DELETE" });
          toast("Crop planting cleared");
          await Promise.all([loadCropSchedulesAndPlantings(), refreshStatus()]);
        } catch (err) {
          toast(err.message, true);
        }
      });
    });
  } catch (err) {
    toast(err.message, true);
  }
}

function renderSelectedScheduleSteps() {
  const sel = byId("view-schedule-select");
  const delBtn = byId("btn-delete-selected-schedule");
  const expBtn = byId("btn-download-selected-csv");
  if (!sel || !sel.value || state.cropSchedules.length === 0) {
    byId("schedule-desc-text").textContent = "No saved crop schedules. Upload a CSV above to create one.";
    byId("schedule-steps-body").innerHTML = "";
    if (delBtn) delBtn.disabled = true;
    if (expBtn) expBtn.disabled = true;
    return;
  }
  const sched = state.cropSchedules.find((s) => String(s.id) === String(sel.value));
  if (!sched) return;
  if (delBtn) delBtn.disabled = false;
  if (expBtn) expBtn.disabled = false;
  byId("schedule-desc-text").textContent = sched.description || "";
  byId("schedule-steps-body").innerHTML = (sched.steps || [])
    .map(
      (st) => `
      <tr>
        <td style="white-space:nowrap">Day ${st.day_from}–${st.day_to}</td>
        <td><strong>${escHtml(st.stage_name)}</strong></td>
        <td>${st.every_n_days}d</td>
        <td>${st.fertiliser_type ? escHtml(st.fertiliser_type) : '<span class="muted">Water only</span>'}</td>
        <td>${st.dose_per_zone > 0 ? `${st.dose_per_zone} ${escHtml(st.unit)}` : "—"}</td>
        <td>${Math.round(st.water_litres).toLocaleString()} L</td>
        <td class="muted">${escHtml(st.notes || "")}</td>
      </tr>`
    )
    .join("");
}

// ---------- Settings / Admin ----------

async function loadSettingsData() {
  const role = state.user.role;
  if (role === "admin") {
    await Promise.all([loadZoneConfigs(), loadCropSchedulesAndPlantings(), loadAdminFertilisers(), loadAdminUsers(), loadAuditLog()]);
  } else if (role === "controller") {
    await Promise.all([loadCropSchedulesAndPlantings(), loadAuditLog()]);
  }
}

async function loadZoneConfigs() {
  try {
    const data = await api("/api/zones/config");
    const s = data.settings || {};
    byId("set-weather-preview").value = s.weather_preview || "";
    byId("set-s2108-hours").value = s.s2108_override_hours || "48";
    byId("set-weather-entity").value = s.weather_entity || "";

    const zones = data.zones || {};
    byId("zone-config-body").innerHTML = [1, 2, 3, 4, 5, 6]
      .map((z) => {
        const cfg = zones[String(z)] || { zone: z, crop: "", crop_a: "", crop_b: "", soil_sensor_entity: "" };
        const ca = cfg.crop_a !== undefined ? cfg.crop_a : cfg.crop || "";
        const cb = cfg.crop_b !== undefined ? cfg.crop_b : cfg.crop || "";
        return `
          <tr>
            <td><strong>Z${z}</strong></td>
            <td><input type="text" id="zc-cropa-${z}" value="${escHtml(ca)}" placeholder="Z${z}a crop" /></td>
            <td><input type="text" id="zc-cropb-${z}" value="${escHtml(cb)}" placeholder="Z${z}b crop" /></td>
            <td><input type="text" id="zc-sensor-${z}" value="${escHtml(cfg.soil_sensor_entity || "")}" placeholder="e.g. sensor.z${z}_soil_moisture" /></td>
            <td><button type="button" class="btn btn-primary btn-sm" data-save-zc="${z}">Save</button></td>
          </tr>`;
      })
      .join("");

    byId("zone-config-body").querySelectorAll("[data-save-zc]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const z = Number(btn.getAttribute("data-save-zc"));
        try {
          await api(`/api/zones/config/${z}`, {
            method: "PATCH",
            body: {
              crop_a: byId(`zc-cropa-${z}`).value.trim(),
              crop_b: byId(`zc-cropb-${z}`).value.trim(),
              soil_sensor_entity: byId(`zc-sensor-${z}`).value.trim()
            }
          });
          toast(`Zone ${z} (a & b) settings saved`);
          await refreshStatus();
        } catch (err) {
          toast(err.message, true);
        }
      });
    });
  } catch (err) {
    toast(err.message, true);
  }
}

async function loadAdminFertilisers() {
  try {
    const data = await api("/api/fertilisers?include_inactive=true");
    const list = data.fertilisers || [];
    byId("fert-catalog-body").innerHTML = list
      .map(
        (f) => `
        <tr>
          <td><strong>${escHtml(f.name)}</strong></td>
          <td><span class="tag">${escHtml(f.default_unit || "kg")}</span></td>
          <td class="muted">${escHtml(f.description || "")}</td>
          <td><span class="tag">${f.active ? "Active" : "Archived"}</span></td>
          <td>
            <button type="button" class="btn btn-ghost btn-sm" data-toggle-fert="${f.id}" data-next="${!f.active}">
              ${f.active ? "Archive" : "Reactivate"}
            </button>
          </td>
        </tr>`
      )
      .join("");
    byId("fert-catalog-body").querySelectorAll("[data-toggle-fert]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-toggle-fert"));
        const active = btn.getAttribute("data-next") === "true";
        try {
          await api(`/api/fertilisers/${id}`, { method: "PATCH", body: { active } });
          toast(active ? "Fertiliser reactivated" : "Fertiliser archived");
          await Promise.all([loadAdminFertilisers(), loadFertilisers()]);
        } catch (err) {
          toast(err.message, true);
        }
      });
    });
  } catch (err) {
    toast(err.message, true);
  }
}

async function loadAdminUsers() {
  try {
    const data = await api("/api/users");
    const users = data.users || [];
    byId("users-table-body").innerHTML = users
      .map((u) => {
        const zStr = u.role === "viewer" ? (u.allowed_zones || []).map((z) => `Z${z}`).join(", ") : "All (1–6)";
        const isSelf = u.id === state.user.id;
        return `
          <tr>
            <td><strong>${escHtml(u.display_name)}</strong><div class="muted">@${escHtml(u.username)}</div></td>
            <td><span class="role-pill role-${escHtml(u.role)}">${escHtml(u.role)}</span></td>
            <td>${escHtml(zStr || "None")}</td>
            <td><span class="tag">${u.active ? "Active" : "Disabled"}</span></td>
            <td style="white-space:nowrap">
              ${
                isSelf
                  ? `<span class="muted">You</span>`
                  : `<button type="button" class="btn btn-ghost btn-sm" data-toggle-user="${u.id}" data-next="${!u.active}">${u.active ? "Disable" : "Enable"}</button>
                     <button type="button" class="btn btn-ghost btn-sm" data-reset-pw="${u.id}" data-uname="${escHtml(u.username)}">Reset PW</button>`
              }
            </td>
          </tr>`;
      })
      .join("");

    byId("users-table-body").querySelectorAll("[data-toggle-user]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-toggle-user"));
        const active = btn.getAttribute("data-next") === "true";
        try {
          await api(`/api/users/${id}`, { method: "PATCH", body: { active } });
          toast(active ? "User enabled" : "User disabled");
          await Promise.all([loadAdminUsers(), loadViewAsOptions()]);
        } catch (err) {
          toast(err.message, true);
        }
      });
    });

    byId("users-table-body").querySelectorAll("[data-reset-pw]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-reset-pw"));
        const uname = btn.getAttribute("data-uname");
        const pw = window.prompt(`Enter new password for @${uname} (min 6 chars):`);
        if (!pw) return;
        if (pw.length < 6) return toast("Password must be at least 6 characters", true);
        try {
          await api(`/api/users/${id}`, { method: "PATCH", body: { password: pw } });
          toast(`Password reset for @${uname}`);
        } catch (err) {
          toast(err.message, true);
        }
      });
    });
  } catch (err) {
    toast(err.message, true);
  }
}

async function loadAuditLog() {
  try {
    const data = await api("/api/audit?limit=100");
    const entries = data.entries || [];
    byId("audit-table-body").innerHTML =
      entries.length === 0
        ? `<tr><td colspan="5" class="muted">No audit entries yet.</td></tr>`
        : entries
            .map(
              (e) => `
              <tr>
                <td style="white-space:nowrap">${escHtml((e.ts || "").slice(0, 19).replace("T", " "))}</td>
                <td><strong>${escHtml(e.username)}</strong></td>
                <td>${escHtml(e.role)}</td>
                <td><span class="tag">${escHtml(e.action)}</span></td>
                <td class="muted">${escHtml(e.details || "")}</td>
              </tr>`
            )
            .join("");
  } catch (err) {
    toast(err.message, true);
  }
}

function renderAccount() {
  const u = state.user;
  byId("acc-name").textContent = u.display_name;
  byId("acc-username").textContent = `@${u.real_username || u.username}`;
  byId("acc-role").textContent = u.impersonating ? `${u.role.toUpperCase()} (previewing from Admin)` : u.role.toUpperCase();
  byId("acc-zones").textContent = (u.allowed_zones || []).map((z) => `Zone ${z}`).join(", ");
  byId("acc-perms").textContent = ROLE_DESCRIPTIONS[u.role] || "";
  renderVersionInfo();
}

// ---------- Event Listeners ----------

function wireEvents() {
  byId("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    byId("login-error").classList.add("hidden");
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        body: {
          username: byId("login-username").value.trim(),
          password: byId("login-password").value
        }
      });
      byId("login-password").value = "";
      await enterApp(data.user);
    } catch (err) {
      byId("login-error").textContent = err.message;
      byId("login-error").classList.remove("hidden");
    }
  });

  // Admin View-As role switcher
  byId("view-as-select").addEventListener("change", (e) => {
    applyViewAsSelection(e.target.value).catch((err) => toast(err.message, true));
  });
  byId("btn-exit-view-as").addEventListener("click", () => {
    byId("view-as-select").value = "self";
    applyViewAsSelection("self").catch((err) => toast(err.message, true));
  });

  // Map 6 Zones | 12 Subzones toggle
  byId("map-subzone-seg").querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      byId("map-subzone-seg").querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.showSubzones = btn.getAttribute("data-sub") === "true";
      renderLiveStatus();
    });
  });

  // Weather strip expand/collapse
  byId("weather-strip").addEventListener("click", () => {
    state.weatherExpanded = !state.weatherExpanded;
    byId("weather-expand").classList.toggle("hidden", !state.weatherExpanded);
    byId("wx-chevron").textContent = state.weatherExpanded ? "Hide ▴" : "Forecast ▾";
  });

  // Drawer close
  byId("btn-close-drawer").addEventListener("click", closeDrawer);
  byId("drawer-backdrop").addEventListener("click", (e) => {
    if (e.target === byId("drawer-backdrop")) closeDrawer();
  });

  // Navigation: left sidebar (web), mobile bottom nav, and subcategory tabs
  document.querySelectorAll("#sidebar-nav .side-link, #bottom-nav button").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
  });
  document.querySelectorAll("#sidebar-nav .side-sublink, .subtab-bar .subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchTab(btn.getAttribute("data-tab"), btn.getAttribute("data-subtab"));
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });

  // STOP ALL
  async function doStopAll() {
    try {
      await api("/api/control/stop", { method: "POST" });
      toast("STOP ALL sent");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  }
  byId("btn-stop-all").addEventListener("click", doStopAll);
  byId("btn-stop-ctrl").addEventListener("click", doStopAll);

  // Clear Fault
  async function doClearFault() {
    try {
      await api("/api/control/clear-fault", { method: "POST" });
      toast("Fault cleared");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  }
  byId("btn-clear-fault-top").addEventListener("click", doClearFault);
  byId("btn-clear-fault-admin").addEventListener("click", doClearFault);

  // Per-Zone Run Builder events
  byId("plan-fert-select").addEventListener("change", () => {
    syncSelectedFertUnit();
    const hasFert = Boolean(byId("plan-fert-select").value);
    if (hasFert) {
      state.planItems.forEach((it) => {
        if (!it.fert_target || it.fert_target <= 0) it.fert_target = 3.0;
      });
    }
    renderPlanBuilder();
  });
  byId("plan-fert-unit").addEventListener("change", renderPlanBuilder);

  byId("btn-plan-copy-first").addEventListener("click", () => {
    if (state.planItems.length < 2) return toast("Add at least 2 zones to copy settings", true);
    const src = state.planItems[0];
    for (let i = 1; i < state.planItems.length; i++) {
      state.planItems[i].water_mode = src.water_mode;
      state.planItems[i].water_litres = src.water_litres;
      state.planItems[i].water_minutes = src.water_minutes;
      state.planItems[i].fert_target = src.fert_target;
    }
    renderPlanBuilder();
    toast(`Copied Zone ${src.zone} settings to all added zones`);
  });

  byId("btn-plan-clear").addEventListener("click", () => {
    state.planItems = [];
    renderPlanBuilder();
  });

  byId("btn-start-plan").addEventListener("click", async () => {
    if (state.planItems.length === 0) return toast("Add at least one zone first", true);
    const ftype = byId("plan-fert-select").value || null;
    const unit = byId("plan-fert-unit").value || "kg";
    const maxMin = Number(byId("plan-fert-maxmin").value || 25);
    const notes = byId("plan-notes-input").value.trim();

    const items = state.planItems.map((it) => ({
      zone: it.zone,
      subzone: it.subzone || "both",
      water_mode: it.water_mode,
      water_litres: it.water_mode === "litres" ? Number(it.water_litres || 0) : null,
      water_minutes: it.water_mode === "time" ? Number(it.water_minutes || 0) : null,
      fert_target: ftype ? Number(it.fert_target || 0) : 0
    }));

    try {
      await api("/api/control/run-plan", {
        method: "POST",
        body: {
          items,
          fertiliser_type: ftype,
          fert_unit: unit,
          max_minutes: maxMin,
          source: "app",
          notes
        }
      });
      byId("plan-notes-input").value = "";
      toast(`Started run across ${items.map((i) => "Z" + i.zone).join(", ")}`);
      switchTab("now");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // S2108 Soil Spot-Check
  byId("btn-log-spot").addEventListener("click", async () => {
    const zone = Number(byId("spot-zone").value);
    const body = { zone, source: "s2108" };
    const m = byId("spot-moisture").value;
    const t = byId("spot-temp").value;
    const ec = byId("spot-ec").value;
    if (m !== "") body.moisture_pct = Number(m);
    if (t !== "") body.temp_c = Number(t);
    if (ec !== "") body.ec_ds_m = Number(ec);
    try {
      await api("/api/control/soil-spot-check", { method: "POST", body });
      byId("spot-moisture").value = "";
      byId("spot-temp").value = "";
      byId("spot-ec").value = "";
      toast(`Soil reading logged for Zone ${zone} (now overrides farm avg on map)`);
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Chart range, zoom reset, soil metrics multi-select & ledger search
  byId("chart-days-chips").querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      byId("chart-days-chips").querySelectorAll(".chip").forEach((b) => b.classList.remove("selected-green"));
      btn.classList.add("selected-green");
      state.chartDays = Number(btn.getAttribute("data-days"));
      if (typeof resetAllChartZooms === "function") resetAllChartZooms();
      loadAnalytics();
    });
  });
  byId("btn-reset-all-zoom").addEventListener("click", () => {
    if (typeof resetAllChartZooms === "function") resetAllChartZooms();
    loadAnalytics();
  });
  byId("chart-soil-metric-chips").querySelectorAll("[data-soil-metric]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const m = btn.getAttribute("data-soil-metric");
      if (state.chartSoilMetrics.has(m)) {
        if (state.chartSoilMetrics.size === 1) return; // keep at least 1 metric visible
        state.chartSoilMetrics.delete(m);
      } else {
        state.chartSoilMetrics.add(m);
      }
      btn.classList.toggle("selected-green", state.chartSoilMetrics.has(m));
      applySoilMetricVisibility();
    });
  });
  byId("fert-search").addEventListener("input", renderFertLedger);

  // Admin Sky & Sensor Settings + Safe Preview Run
  byId("btn-save-app-settings").addEventListener("click", async () => {
    try {
      await api("/api/settings/app", {
        method: "PATCH",
        body: {
          weather_preview: byId("set-weather-preview").value,
          s2108_override_hours: Number(byId("set-s2108-hours").value || 48),
          weather_entity: byId("set-weather-entity").value.trim()
        }
      });
      toast("Sky & sensor settings updated");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  byId("btn-preview-fert-run").addEventListener("click", async () => {
    try {
      await api("/api/preview/run", { method: "POST", body: { enabled: true } });
      toast("Active fertigation simulation started (no relays switched)");
      switchTab("now");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  async function stopPreviewRun() {
    try {
      await api("/api/preview/run", { method: "POST", body: { enabled: false } });
      toast("Simulation ended — back to live idle map");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  }
  byId("btn-stop-preview-run").addEventListener("click", stopPreviewRun);
  byId("btn-end-preview-run").addEventListener("click", stopPreviewRun);

  // Kill Switch
  byId("btn-kill-on").addEventListener("click", async () => {
    try { await api("/api/control/kill-switch", { method: "POST", body: { allowed: true } }); toast("7.5 hp pump ALLOWED"); await refreshStatus(); } catch (err) { toast(err.message, true); }
  });
  byId("btn-kill-off").addEventListener("click", async () => {
    if (!window.confirm("Lock OFF the 7.5 hp pump kill switch?")) return;
    try { await api("/api/control/kill-switch", { method: "POST", body: { allowed: false } }); toast("7.5 hp pump KILLED"); await refreshStatus(); } catch (err) { toast(err.message, true); }
  });

  // Schedule & Safety
  byId("btn-save-schedule").addEventListener("click", async () => {
    const peak = {};
    for (let z = 1; z <= 6; z++) peak[String(z)] = Number(byId(`sched-z-${z}`).value || 0);
    const timeVal = byId("sched-time").value;
    try {
      await api("/api/control/schedule", {
        method: "POST",
        body: {
          enabled: byId("sched-enabled").value === "true",
          start_time: timeVal.length === 5 ? `${timeVal}:00` : timeVal,
          rain_skip_mm: Number(byId("sched-rain").value || 0),
          peak_litres: peak
        }
      });
      toast("Schedule updated");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  byId("btn-save-safety").addEventListener("click", async () => {
    try {
      await api("/api/control/safety", {
        method: "POST",
        body: {
          zones_at_once: Number(byId("safe-zones").value),
          overpressure_trip_bar: Number(byId("safe-overp").value),
          burst_low_pressure_bar: Number(byId("safe-lowp").value),
          no_flow_trip_s: Number(byId("safe-noflow").value),
          resume_delay_s: Number(byId("safe-resume").value),
          fallback_litres: Number(byId("safe-fallback").value)
        }
      });
      toast("Safety limits updated");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Add Fertiliser
  byId("btn-add-fert").addEventListener("click", async () => {
    const name = byId("new-fert-name").value.trim();
    const default_unit = byId("new-fert-unit").value;
    const description = byId("new-fert-desc").value.trim();
    if (!name) return toast("Enter fertiliser name", true);
    try {
      await api("/api/fertilisers", { method: "POST", body: { name, description, default_unit } });
      byId("new-fert-name").value = "";
      byId("new-fert-desc").value = "";
      toast(`Added fertiliser: ${name} (${default_unit})`);
      await Promise.all([loadAdminFertilisers(), loadFertilisers()]);
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Create User
  byId("nu-role").addEventListener("change", () => {
    byId("nu-zones-wrap").classList.toggle("hidden", byId("nu-role").value !== "viewer");
  });

  byId("create-user-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const role = byId("nu-role").value;
    const allowed_zones = role === "viewer" ? Array.from(state.newUserZones).sort((a, b) => a - b) : [1, 2, 3, 4, 5, 6];
    if (role === "viewer" && allowed_zones.length === 0) return toast("Select at least one zone for Viewer", true);
    try {
      await api("/api/users", {
        method: "POST",
        body: {
          username: byId("nu-username").value.trim(),
          display_name: byId("nu-display").value.trim(),
          role,
          password: byId("nu-password").value,
          allowed_zones
        }
      });
      byId("nu-username").value = "";
      byId("nu-display").value = "";
      byId("nu-password").value = "";
      toast("User created");
      await Promise.all([loadAdminUsers(), loadViewAsOptions()]);
    } catch (err) {
      toast(err.message, true);
    }
  });

  byId("btn-refresh-audit").addEventListener("click", loadAuditLog);

  // Crop Schedule & Planting actions
  byId("view-schedule-select").addEventListener("change", renderSelectedScheduleSteps);

  byId("btn-save-planting").addEventListener("click", async () => {
    const slots = Array.from(state.plantSlots).sort();
    const schedule_id = Number(byId("plant-schedule").value);
    const sow_date = byId("plant-sow-date").value;
    const variety = byId("plant-variety").value.trim();
    if (slots.length === 0) return toast("Select at least one subzone (e.g. Z1a, Z1b, Z2a)", true);
    if (!schedule_id || !sow_date) return toast("Select a crop schedule and sow date", true);
    try {
      await api("/api/crops/plantings/batch", {
        method: "POST",
        body: { slots, schedule_id, sow_date, variety }
      });
      const ac = (slots.length * 0.1965 * 2.47105).toFixed(2);
      byId("plant-variety").value = "";
      toast(`Tagged ${slots.map((s) => "Z" + s).join(", ")} (${ac} ac, sown ${sow_date})`);
      await Promise.all([loadCropSchedulesAndPlantings(), refreshStatus()]);
    } catch (err) {
      toast(err.message, true);
    }
  });

  byId("btn-clear-plant-slots").addEventListener("click", () => {
    state.plantSlots.clear();
    renderPlantSlotChips();
  });

  byId("btn-upload-csv").addEventListener("click", async () => {
    const name = byId("csv-crop-name").value.trim();
    const description = byId("csv-crop-desc").value.trim();
    const fileInput = byId("csv-file-input");
    if (!name) return toast("Enter a crop schedule name", true);
    if (!fileInput.files || fileInput.files.length === 0) return toast("Choose a .csv file to upload", true);
    try {
      const csv_text = await fileInput.files[0].text();
      await api("/api/crops/schedules/import-csv", {
        method: "POST",
        body: { name, description, csv_text }
      });
      byId("csv-crop-name").value = "";
      byId("csv-crop-desc").value = "";
      fileInput.value = "";
      toast(`Uploaded crop schedule: ${name}`);
      await Promise.all([loadCropSchedulesAndPlantings(), refreshStatus()]);
    } catch (err) {
      toast(err.message, true);
    }
  });

  byId("btn-download-sample-csv").addEventListener("click", () => {
    const first = state.cropSchedules[0];
    if (first) window.open(`/api/crops/schedules/${first.id}/csv`, "_blank");
  });

  byId("btn-download-selected-csv").addEventListener("click", () => {
    const sid = byId("view-schedule-select").value;
    if (sid) window.open(`/api/crops/schedules/${sid}/csv`, "_blank");
  });

  byId("btn-delete-selected-schedule").addEventListener("click", async () => {
    const sid = byId("view-schedule-select").value;
    if (!sid) return;
    const sched = state.cropSchedules.find((s) => String(s.id) === String(sid));
    const name = sched ? sched.name : `#${sid}`;
    if (!window.confirm(`Delete crop schedule "${name}"?\n\nAny zone/subzone currently tagged with this schedule will also be cleared.`)) {
      return;
    }
    try {
      await api(`/api/crops/schedules/${sid}`, { method: "DELETE" });
      toast(`Deleted crop schedule: ${name}`);
      await Promise.all([loadCropSchedulesAndPlantings(), refreshStatus()]);
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Change Password
  byId("change-pw-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/auth/password", {
        method: "POST",
        body: {
          current_password: byId("pw-current").value,
          new_password: byId("pw-new").value
        }
      });
      byId("pw-current").value = "";
      byId("pw-new").value = "";
      toast("Password updated");
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Logout
  byId("btn-logout").addEventListener("click", async () => {
    try { await api("/api/auth/logout", { method: "POST" }); } catch (_) {}
    showLogin();
  });
}

// ---------- Init ----------

async function boot() {
  if (window.WeatherFX) {
    window.WeatherFX.init("weather-canvas");
  }
  wireEvents();
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
  try {
    const data = await api("/api/auth/me");
    await enterApp(data.user);
  } catch (_) {
    showLogin();
  }
}

boot();
