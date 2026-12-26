/* Farm Control PWA Frontend — Role-based irrigation, fertigation, soil analytics & admin */

const state = {
  user: null,
  farm: null,
  activeTab: "now",
  pollTimer: null,
  runZones: new Set([1]),
  fertZones: new Set([1]),
  newUserZones: new Set([1, 2]),
  chartZone: null, // null = overall farm
  chartDays: 30,
  lastFertRecords: [],
  fertilisers: [],
  scheduleLoaded: false,
  safetyLoaded: false
};

const ROLE_DESCRIPTIONS = {
  admin: "Full access: irrigation, fertigation, fault clearing, 7.5 hp kill switch, safety limits, schedule, fertiliser catalog, user management, and audit log.",
  controller: "Supervisor access: irrigation, fertigation, S2108 tagging, daily schedule & peak zone litres, all farm charts, and audit log.",
  caretaker: "Field operator access: run/stop irrigation, fertigate & log fertiliser type/kg, S2108 soil spot-checks, and view all farm charts.",
  viewer: "Read-only tenant access: live status, water, fertigation, and soil charts strictly limited to assigned zones."
};

// ---------- Helpers ----------

async function api(path, options = {}) {
  const opts = {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options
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

// ---------- Auth & Shell ----------

function showLogin() {
  clearInterval(state.pollTimer);
  state.pollTimer = null;
  state.user = null;
  byId("app-shell").classList.add("hidden");
  byId("login-view").classList.remove("hidden");
}

async function enterApp(user) {
  state.user = user;
  state.scheduleLoaded = false;
  state.safetyLoaded = false;
  byId("login-view").classList.add("hidden");
  byId("app-shell").classList.remove("hidden");

  applyRoleVisibility();
  buildStaticChips();
  renderAccount();
  switchTab("now");

  await Promise.all([refreshStatus(), loadFertilisers()]);
  clearInterval(state.pollTimer);
  state.pollTimer = setInterval(refreshStatus, 4000);
}

function applyRoleVisibility() {
  const role = state.user.role;
  const pill = byId("role-pill");
  pill.textContent = role.toUpperCase();
  pill.className = `role-pill role-${role}`;

  // Filter nav buttons by data-roles
  document.querySelectorAll("[data-roles]").forEach((btn) => {
    const allowed = btn.getAttribute("data-roles").split(",");
    btn.classList.toggle("hidden", !allowed.includes(role));
  });

  const canControl = ["admin", "controller", "caretaker"].includes(role);
  byId("stop-bar").classList.toggle("hidden", !canControl);

  // Settings sections
  byId("sec-admin-hw").classList.toggle("hidden", role !== "admin");
  byId("sec-safety").classList.toggle("hidden", role !== "admin");
  byId("sec-ferts").classList.toggle("hidden", role !== "admin");
  byId("sec-users").classList.toggle("hidden", role !== "admin");
  byId("sec-schedule").classList.toggle("hidden", !["admin", "controller"].includes(role));
  byId("sec-audit").classList.toggle("hidden", !["admin", "controller"].includes(role));
}

function switchTab(tabName) {
  const navBtn = document.querySelector(`#desktop-nav button[data-tab="${tabName}"]`);
  if (navBtn && navBtn.classList.contains("hidden")) {
    tabName = "now";
  }
  state.activeTab = tabName;
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
  const target = byId(`tab-${tabName}`);
  if (target) target.classList.remove("hidden");

  document.querySelectorAll("#desktop-nav button, #bottom-nav button").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-tab") === tabName);
  });

  if (tabName === "charts") {
    loadAnalytics();
  } else if (tabName === "settings") {
    loadSettingsData();
  }
}

function buildStaticChips() {
  const allowed = state.user.allowed_zones || [1, 2, 3, 4, 5, 6];
  state.runZones = new Set([allowed[0] || 1]);
  state.fertZones = new Set([allowed[0] || 1]);
  state.chartZone = null;

  // Control: Run zone chips
  renderToggleChips("run-zone-chips", allowed, state.runZones);
  renderToggleChips("fert-zone-chips", allowed, state.fertZones);
  renderToggleChips("nu-zone-chips", [1, 2, 3, 4, 5, 6], state.newUserZones);

  // Analytics scope chips
  const scopeEl = byId("chart-scope-chips");
  const scopeBtns = [`<button type="button" class="chip selected-green" data-zone="all">Overall Farm</button>`];
  allowed.forEach((z) => {
    scopeBtns.push(`<button type="button" class="chip" data-zone="${z}">Z${z}</button>`);
  });
  scopeEl.innerHTML = scopeBtns.join("");
  scopeEl.querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      scopeEl.querySelectorAll(".chip").forEach((b) => b.classList.remove("selected-green"));
      btn.classList.add("selected-green");
      const val = btn.getAttribute("data-zone");
      state.chartZone = val === "all" ? null : Number(val);
      loadAnalytics();
    });
  });

  // Schedule peak litre inputs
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

// ---------- Live Status ----------

async function refreshStatus() {
  if (!state.user) return;
  try {
    const data = await api("/api/status");
    state.farm = data.farm;
    renderLiveStatus();
  } catch (err) {
    byId("header-ha-status").textContent = "Offline / reconnecting...";
  }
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
    byId("header-ha-status").textContent = "Demo Mode (set HA_URL to connect)";
  }

  // State banner
  const banner = byId("state-banner");
  const stLower = String(f.state || "idle").toLowerCase();
  const hasFault = f.fault && f.fault !== "none" && f.fault !== "unknown";
  banner.classList.toggle("state-running", stLower.includes("run") || f.pump_running);
  banner.classList.toggle("state-fault", hasFault || stLower.includes("fault"));
  byId("live-state").textContent = f.state || "unknown";
  byId("live-last-event").textContent = f.last_event || "Ready";
  byId("live-water-today").textContent = fmt(f.water_today_m3, 2, "0.00");
  byId("live-daily-target").textContent = fmt(f.daily_target_l, 0, "0");

  // Fault banner
  const fb = byId("fault-banner");
  fb.classList.toggle("hidden", !hasFault);
  if (hasFault) {
    byId("fault-text").textContent = f.fault;
    byId("btn-clear-fault-top").classList.toggle("hidden", state.user.role !== "admin");
  }

  // Hydraulics
  byId("m-p1").textContent = fmt(f.p1_bar, 2);
  byId("m-p2").textContent = fmt(f.p2_bar, 2);
  byId("m-dp").textContent = fmt(f.filter_dp_bar, 2);
  byId("m-flow").textContent = fmt(f.flow_m3h, 1);
  byId("m-tank").textContent = fmt(f.tank_kg, 1);
  byId("m-fert-valve").textContent = f.fert_valve ? "OPEN" : "CLOSED";

  // Hardware pills
  const pills = [
    { label: f.grid_ok ? "3-Phase OK" : "3-Phase LOST", cls: f.grid_ok ? "ok" : "bad" },
    { label: f.auto_sel ? "Selector AUTO" : "Selector MANUAL/OFF", cls: f.auto_sel ? "ok" : "warn" },
    { label: f.pump_running ? "Pump RUNNING" : "Pump OFF", cls: f.pump_running ? "ok" : "" },
    { label: f.kill_switch_allowed ? "7.5 hp Allowed" : "7.5 hp KILLED", cls: f.kill_switch_allowed ? "ok" : "bad" },
    { label: f.tripped ? "E-Stop / Overload TRIP" : "No Overload Trip", cls: f.tripped ? "bad" : "ok" },
    { label: f.filter_needs_cleaning ? "Filter Clean Needed" : "Filter OK", cls: f.filter_needs_cleaning ? "warn" : "ok" }
  ];
  byId("hw-pills").innerHTML = pills
    .map((p) => `<span class="status-pill ${p.cls}">${escHtml(p.label)}</span>`)
    .join("");

  // Zones
  const zoneKeys = Object.keys(f.zones || {}).sort((a, b) => Number(a) - Number(b));
  byId("zones-scope-note").textContent =
    state.user.role === "viewer" ? `(Assigned: ${zoneKeys.map((z) => "Z" + z).join(", ")})` : "(All 6 Zones)";
  byId("zones-grid").innerHTML = zoneKeys
    .map((zk) => {
      const z = f.zones[zk];
      return `
        <div class="zone-card ${z.valve ? "open" : ""}">
          <div class="zone-head">
            <span>Zone ${zk}</span>
            <span class="zone-dot"></span>
          </div>
          <div class="zone-meta">${z.valve ? "OPEN — watering" : "Closed"}</div>
          <div class="zone-meta">Owed: <strong>${fmt(z.owed_l, 0, "0")} L</strong></div>
        </div>`;
    })
    .join("");

  // Live Soil
  const s = f.soil || {};
  byId("soil-ms01").textContent = fmt(s.ms01_moisture_pct, 1);
  byId("soil-s2108-zone").textContent = `Z${s.s2108_zone || 1}`;
  byId("soil-s2108-m").textContent = fmt(s.s2108_moisture_pct, 1);
  byId("soil-s2108-t").textContent = fmt(s.s2108_temp_c, 1);
  byId("soil-s2108-ec").textContent = fmt(s.s2108_ec_ds_m, 2);
  byId("soil-s2108-pec").textContent = fmt(s.s2108_pore_ec_ds_m, 2);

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

// ---------- Fertilisers ----------

async function loadFertilisers() {
  try {
    const data = await api("/api/fertilisers");
    state.fertilisers = data.fertilisers || [];
    const sel = byId("fert-type-select");
    sel.innerHTML = state.fertilisers
      .map((f) => `<option value="${escHtml(f.name)}">${escHtml(f.name)}${f.description ? " — " + escHtml(f.description) : ""}</option>`)
      .join("");
  } catch (err) {
    toast(err.message, true);
  }
}

// ---------- Analytics ----------

async function loadAnalytics() {
  const qs = new URLSearchParams({ days: String(state.chartDays) });
  if (state.chartZone !== null) qs.set("zone", String(state.chartZone));
  try {
    const data = await api(`/api/analytics/summary?${qs.toString()}`);
    const w = data.water;
    const f = data.fertigation;
    const s = data.soil;

    byId("kpi-water").textContent = Math.round(w.total_litres || 0).toLocaleString();
    byId("kpi-fert").textContent = fmt(f.total_kg, 2, "0.00");
    byId("kpi-fert-runs").textContent = String((f.records || []).length);

    // Water chart + per-zone breakdown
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
            <div class="bar-track"><div class="bar-fill" style="width:${pct.toFixed(1)}%;background:${ZONE_COLORS[zk] || "#38bdf8"}"></div></div>
            <strong style="text-align:right">${Math.round(val).toLocaleString()} L</strong>
          </div>`;
      })
      .join("");

    // Fertigation chart + ledger
    renderFertChart(byId("chart-fert"), byId("fert-type-breakdown"), f);
    state.lastFertRecords = f.records || [];
    renderFertLedger();

    // Soil charts + latest table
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
    if (!q) return true;
    const hay = `${r.fertiliser_type} ${r.triggered_by} ${r.source} ${r.notes} ${(r.zones || []).map((z) => "z" + z).join(" ")}`.toLowerCase();
    return hay.includes(q);
  });
  const tbody = byId("fert-ledger-body");
  if (rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted">No matching fertigation records.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows
    .map((r) => {
      const zStr = (r.zones || []).map((z) => `Z${z}`).join(", ");
      const act = r.actual_kg !== null && r.actual_kg !== undefined ? `${fmt(r.actual_kg, 2)} kg` : "pending";
      const srcCls = r.source === "tough" ? "tag-tough" : "tag-app";
      return `
        <tr>
          <td style="white-space:nowrap">${escHtml((r.ts || "").slice(0, 16).replace("T", " "))}</td>
          <td><strong>${escHtml(zStr)}</strong></td>
          <td>${escHtml(r.fertiliser_type)}</td>
          <td>${fmt(r.target_kg, 2)} / <strong>${act}</strong></td>
          <td>${escHtml(r.triggered_by)}</td>
          <td><span class="tag ${srcCls}">${escHtml(r.source)}</span></td>
          <td class="muted">${escHtml(r.notes || "")}</td>
        </tr>`;
    })
    .join("");
}

// ---------- Settings / Admin ----------

async function loadSettingsData() {
  const role = state.user.role;
  if (role === "admin") {
    await Promise.all([loadAdminFertilisers(), loadAdminUsers(), loadAuditLog()]);
  } else if (role === "controller") {
    await loadAuditLog();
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
          await loadAdminUsers();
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
        if (pw.length < 6) {
          toast("Password must be at least 6 characters", true);
          return;
        }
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

// ---------- Account ----------

function renderAccount() {
  const u = state.user;
  byId("acc-name").textContent = u.display_name;
  byId("acc-username").textContent = `@${u.username}`;
  byId("acc-role").textContent = u.role.toUpperCase();
  byId("acc-zones").textContent = (u.allowed_zones || []).map((z) => `Zone ${z}`).join(", ");
  byId("acc-perms").textContent = ROLE_DESCRIPTIONS[u.role] || "";
}

// ---------- Event Listeners ----------

function wireEvents() {
  // Login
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

  // Navigation
  document.querySelectorAll("#desktop-nav button, #bottom-nav button").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
  });

  // STOP ALL buttons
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

  // Clear Fault (Admin)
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

  // Run presets
  byId("run-litre-presets").querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      byId("run-litre-presets").querySelectorAll(".chip").forEach((b) => b.classList.remove("selected-green"));
      btn.classList.add("selected-green");
      byId("run-litres-input").value = btn.getAttribute("data-litres");
    });
  });

  // Start Irrigation
  byId("btn-start-run").addEventListener("click", async () => {
    const zones = Array.from(state.runZones).sort((a, b) => a - b);
    const litres = Number(byId("run-litres-input").value);
    if (zones.length === 0) return toast("Select at least one zone", true);
    if (!litres || litres <= 0) return toast("Enter valid litres", true);
    try {
      await api("/api/control/run", {
        method: "POST",
        body: { zones, litres_per_zone: litres }
      });
      toast(`Started irrigation on Z${zones.join(", Z")} (${litres} L/zone)`);
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Start Fertigation
  byId("btn-start-fert").addEventListener("click", async () => {
    const zones = Array.from(state.fertZones).sort((a, b) => a - b);
    const ftype = byId("fert-type-select").value;
    const kg = Number(byId("fert-kg-input").value);
    const waterL = Number(byId("fert-water-input").value || 0);
    const maxMin = Number(byId("fert-maxmin-input").value || 20);
    const notes = byId("fert-notes-input").value.trim();
    if (zones.length === 0) return toast("Select at least one zone", true);
    if (!ftype) return toast("Select a fertiliser type", true);
    if (!kg || kg <= 0) return toast("Enter valid dose in kg", true);
    try {
      await api("/api/control/fertigate", {
        method: "POST",
        body: {
          zones,
          fertiliser_type: ftype,
          target_kg: kg,
          water_litres: waterL,
          max_minutes: maxMin,
          source: "app",
          notes
        }
      });
      byId("fert-notes-input").value = "";
      toast(`Fertigation logged: ${kg} kg ${ftype} → Z${zones.join(", Z")}`);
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
      toast(`Soil reading logged for Zone ${zone}`);
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Chart days chips
  byId("chart-days-chips").querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      byId("chart-days-chips").querySelectorAll(".chip").forEach((b) => b.classList.remove("selected-green"));
      btn.classList.add("selected-green");
      state.chartDays = Number(btn.getAttribute("data-days"));
      loadAnalytics();
    });
  });

  byId("fert-search").addEventListener("input", renderFertLedger);

  // Kill Switch
  byId("btn-kill-on").addEventListener("click", async () => {
    try {
      await api("/api/control/kill-switch", { method: "POST", body: { allowed: true } });
      toast("7.5 hp pump ALLOWED");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });
  byId("btn-kill-off").addEventListener("click", async () => {
    if (!window.confirm("Lock OFF the 7.5 hp pump kill switch?")) return;
    try {
      await api("/api/control/kill-switch", { method: "POST", body: { allowed: false } });
      toast("7.5 hp pump KILLED");
      await refreshStatus();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Save Schedule
  byId("btn-save-schedule").addEventListener("click", async () => {
    const peak = {};
    for (let z = 1; z <= 6; z++) {
      peak[String(z)] = Number(byId(`sched-z-${z}`).value || 0);
    }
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

  // Save Safety Limits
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
    const description = byId("new-fert-desc").value.trim();
    if (!name) return toast("Enter fertiliser name", true);
    try {
      await api("/api/fertilisers", { method: "POST", body: { name, description } });
      byId("new-fert-name").value = "";
      byId("new-fert-desc").value = "";
      toast(`Added fertiliser: ${name}`);
      await Promise.all([loadAdminFertilisers(), loadFertilisers()]);
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Create User role toggle for Viewer zones
  byId("nu-role").addEventListener("change", () => {
    byId("nu-zones-wrap").classList.toggle("hidden", byId("nu-role").value !== "viewer");
  });

  byId("create-user-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const role = byId("nu-role").value;
    const allowed_zones = role === "viewer" ? Array.from(state.newUserZones).sort((a, b) => a - b) : [1, 2, 3, 4, 5, 6];
    if (role === "viewer" && allowed_zones.length === 0) {
      return toast("Select at least one zone for Viewer", true);
    }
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
      await loadAdminUsers();
    } catch (err) {
      toast(err.message, true);
    }
  });

  byId("btn-refresh-audit").addEventListener("click", loadAuditLog);

  // Change own password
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
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch (_) {}
    showLogin();
  });
}

// ---------- Init ----------

async function boot() {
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
