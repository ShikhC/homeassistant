/* Zero-dependency Interactive Offline SVG Analytics Engine (v1.6.0)
 * - Zoom In / Zoom Out (toolbar buttons, mouse wheel, click-and-drag brush zoom, double-click reset)
 * - Pan Left / Pan Right when zoomed
 * - Interactive Hover / Touch Crosshair & Floating Data Tooltip
 * - Clickable Multi-Select Series Legend (live toggle + dynamic Y-axis rescale)
 */

const ZONE_COLORS = {
  "0": "#94a3b8",
  "1": "#60a5fa",
  "2": "#34d399",
  "3": "#c084fc",
  "4": "#e2b96f",
  "5": "#2dd4bf",
  "6": "#f472b6"
};

const PALETTE = [
  "#60a5fa", "#34d399", "#c084fc", "#e2b96f", "#2dd4bf",
  "#f472b6", "#818cf8", "#fb923c", "#a3e635", "#38bdf8"
];

const _chartRegistry = new Map();

function escHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function shortDate(iso) {
  if (!iso) return "";
  return iso.slice(5, 10);
}

function fmtShortTs(ms) {
  const d = new Date(ms);
  const m = d.toLocaleString("en-US", { month: "short", timeZone: "UTC" });
  const day = String(d.getUTCDate()).padStart(2, "0");
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  return `${m} ${day} ${hh}:${mm}`;
}

function fmtShortDay(isoDay) {
  const d = new Date(`${isoDay}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return shortDate(isoDay);
  const m = d.toLocaleString("en-US", { month: "short", timeZone: "UTC" });
  return `${m} ${String(d.getUTCDate()).padStart(2, "0")}`;
}

function emptyChart(container, msg) {
  if (!container) return;
  container.innerHTML = `<div class="chart-empty">${escHtml(msg)}</div>`;
}

function getChartState(id) {
  if (!_chartRegistry.has(id)) {
    _chartRegistry.set(id, { vStart: 0, vEnd: 1, hidden: new Set() });
  }
  return _chartRegistry.get(id);
}

function resetAllChartZooms() {
  _chartRegistry.forEach((st) => {
    st.vStart = 0;
    st.vEnd = 1;
  });
}

function clampWindow(st, s, e, minSpan = 0.06) {
  let span = Math.max(minSpan, Math.min(1, e - s));
  let ns = Math.max(0, Math.min(1 - span, s));
  let ne = ns + span;
  if (ne > 1) {
    ne = 1;
    ns = Math.max(0, 1 - span);
  }
  st.vStart = ns;
  st.vEnd = ne;
}

function zoomWindow(st, factor, anchorFrac = 0.5, minSpan = 0.06) {
  const curSpan = st.vEnd - st.vStart;
  const newSpan = Math.max(minSpan, Math.min(1, curSpan * factor));
  const anchorVal = st.vStart + curSpan * anchorFrac;
  const ns = anchorVal - newSpan * anchorFrac;
  clampWindow(st, ns, ns + newSpan, minSpan);
}

function panWindow(st, dirFrac) {
  const curSpan = st.vEnd - st.vStart;
  if (curSpan >= 0.999) return;
  const delta = curSpan * dirFrac;
  clampWindow(st, st.vStart + delta, st.vEnd + delta);
}

function buildToolbarHtml(rangeText, zoomFactor, canZoomOut, canPanLeft, canPanRight) {
  const zoomBadge = zoomFactor > 1.05 ? `${zoomFactor.toFixed(1)}×` : "1.0×";
  return `
    <div class="chart-toolbar">
      <div class="chart-range-info">
        <span class="chart-range-text">${escHtml(rangeText)}</span>
        <span class="chart-zoom-pill">${zoomBadge}</span>
        <span class="chart-hint">Drag to zoom · Scroll to scale</span>
      </div>
      <div class="chart-tools">
        <button type="button" class="btn-icon" data-ct="pan-left" title="Pan left" ${canPanLeft ? "" : "disabled"}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>
        </button>
        <button type="button" class="btn-icon" data-ct="pan-right" title="Pan right" ${canPanRight ? "" : "disabled"}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
        </button>
        <button type="button" class="btn-icon" data-ct="zoom-out" title="Zoom out" ${canZoomOut ? "" : "disabled"}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="8" y1="11" x2="14" y2="11"/></svg>
        </button>
        <button type="button" class="btn-icon" data-ct="zoom-in" title="Zoom in">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/></svg>
        </button>
        <button type="button" class="btn-icon btn-icon-text" data-ct="reset" title="Reset zoom" ${canZoomOut ? "" : "disabled"}>Reset</button>
      </div>
    </div>`;
}

function buildInteractiveLegendHtml(items, hiddenSet) {
  if (!items || items.length === 0) return "";
  const anyHidden = items.some((it) => hiddenSet.has(it.key));
  const chips = items
    .map((it) => {
      const off = hiddenSet.has(it.key);
      return `<button type="button" class="legend-chip ${off ? "is-off" : ""}" data-legend-key="${escHtml(it.key)}" title="Click to toggle ${escHtml(it.label)}">
        <span class="legend-dot" style="background:${off ? "#475569" : it.color}"></span>
        <span>${escHtml(it.label)}</span>
      </button>`;
    })
    .join("");
  const resetBtn = anyHidden
    ? `<button type="button" class="legend-chip legend-show-all" data-legend-all="1">Show all</button>`
    : "";
  return `<div class="chart-legend">${chips}${resetBtn}</div>`;
}

function attachChartInteractions(container, st, cfg, rerender) {
  const { W, padL, padR, padT, plotW, plotH, minSpan, onHover } = cfg;

  // Toolbar controls
  container.querySelectorAll("[data-ct]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const act = btn.getAttribute("data-ct");
      if (act === "zoom-in") zoomWindow(st, 0.62, 0.5, minSpan);
      else if (act === "zoom-out") zoomWindow(st, 1.6, 0.5, minSpan);
      else if (act === "pan-left") panWindow(st, -0.35);
      else if (act === "pan-right") panWindow(st, 0.35);
      else if (act === "reset") { st.vStart = 0; st.vEnd = 1; }
      rerender();
    });
  });

  // Clickable multi-select legend
  container.querySelectorAll("[data-legend-key]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const k = btn.getAttribute("data-legend-key");
      if (st.hidden.has(k)) st.hidden.delete(k);
      else st.hidden.add(k);
      rerender();
    });
  });
  const showAll = container.querySelector("[data-legend-all]");
  if (showAll) {
    showAll.addEventListener("click", () => {
      st.hidden.clear();
      rerender();
    });
  }

  const stage = container.querySelector(".chart-stage");
  const svg = container.querySelector("svg.ic-svg");
  const tooltip = container.querySelector(".chart-tooltip");
  const crosshair = container.querySelector(".ic-crosshair");
  const brush = container.querySelector(".ic-brush");
  if (!stage || !svg) return;

  function clientToPlot(clientX) {
    const rect = svg.getBoundingClientRect();
    const scaleX = W / Math.max(1, rect.width);
    const svgX = (clientX - rect.left) * scaleX;
    const clampedX = Math.max(padL, Math.min(W - padR, svgX));
    const frac = (clampedX - padL) / Math.max(1, plotW);
    return { svgX: clampedX, frac, relPxX: clientX - rect.left, rectW: rect.width };
  }

  let dragStartFrac = null;
  let dragStartSvgX = null;

  svg.addEventListener("wheel", (e) => {
    e.preventDefault();
    const { frac } = clientToPlot(e.clientX);
    const factor = e.deltaY < 0 ? 0.75 : 1.33;
    zoomWindow(st, factor, frac, minSpan);
    rerender();
  }, { passive: false });

  svg.addEventListener("dblclick", () => {
    st.vStart = 0;
    st.vEnd = 1;
    rerender();
  });

  svg.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    const p = clientToPlot(e.clientX);
    dragStartFrac = p.frac;
    dragStartSvgX = p.svgX;
    svg.setPointerCapture(e.pointerId);
    if (brush) {
      brush.setAttribute("x", p.svgX.toFixed(1));
      brush.setAttribute("width", "0");
      brush.classList.remove("hidden");
    }
  });

  svg.addEventListener("pointermove", (e) => {
    const p = clientToPlot(e.clientX);
    if (dragStartFrac !== null && brush) {
      const x1 = Math.min(dragStartSvgX, p.svgX);
      const w = Math.abs(p.svgX - dragStartSvgX);
      brush.setAttribute("x", x1.toFixed(1));
      brush.setAttribute("width", w.toFixed(1));
      if (tooltip) tooltip.classList.add("hidden");
      if (crosshair) crosshair.classList.add("hidden");
      return;
    }

    if (onHover && tooltip && crosshair) {
      const hit = onHover(p.frac);
      if (!hit) {
        tooltip.classList.add("hidden");
        crosshair.classList.add("hidden");
        return;
      }
      crosshair.setAttribute("x1", hit.svgX.toFixed(1));
      crosshair.setAttribute("x2", hit.svgX.toFixed(1));
      crosshair.classList.remove("hidden");

      tooltip.innerHTML = hit.html;
      tooltip.classList.remove("hidden");
      const preferLeft = p.relPxX > p.rectW * 0.58;
      const tipW = tooltip.offsetWidth || 170;
      const leftPx = preferLeft
        ? Math.max(8, p.relPxX - tipW - 14)
        : Math.min(p.rectW - tipW - 8, p.relPxX + 14);
      tooltip.style.left = `${leftPx}px`;
      tooltip.style.top = "10px";
    }
  });

  function endDrag(e) {
    if (dragStartFrac === null) return;
    const p = clientToPlot(e.clientX);
    const f1 = Math.min(dragStartFrac, p.frac);
    const f2 = Math.max(dragStartFrac, p.frac);
    dragStartFrac = null;
    dragStartSvgX = null;
    if (brush) brush.classList.add("hidden");
    if (f2 - f1 > 0.03) {
      const curSpan = st.vEnd - st.vStart;
      const ns = st.vStart + curSpan * f1;
      const ne = st.vStart + curSpan * f2;
      clampWindow(st, ns, ne, minSpan);
      rerender();
    }
  }

  svg.addEventListener("pointerup", endDrag);
  svg.addEventListener("pointercancel", () => {
    dragStartFrac = null;
    dragStartSvgX = null;
    if (brush) brush.classList.add("hidden");
  });

  svg.addEventListener("pointerleave", () => {
    if (dragStartFrac === null) {
      if (tooltip) tooltip.classList.add("hidden");
      if (crosshair) crosshair.classList.add("hidden");
    }
  });
}

// ---------- 1. Interactive Stacked Bar Chart (Water Delivered & Fertigation) ----------

function renderInteractiveBarChart(container, config) {
  const { id, rows, seriesItems, unit, valueOf, labelOf, emptyMsg } = config;
  if (!container) return;
  if (!rows || rows.length === 0 || !seriesItems || seriesItems.length === 0) {
    emptyChart(container, emptyMsg);
    return;
  }

  const st = getChartState(id);
  const minSpan = Math.min(1, Math.max(0.08, 2 / Math.max(2, rows.length)));

  function draw() {
    const n = rows.length;
    const iStart = Math.max(0, Math.min(n - 1, Math.floor(st.vStart * n)));
    const iEnd = Math.max(iStart + 1, Math.min(n, Math.ceil(st.vEnd * n)));
    const visible = rows.slice(iStart, iEnd);
    const activeSeries = seriesItems.filter((s) => !st.hidden.has(s.key));

    const W = 720;
    const H = 235;
    const padL = 56, padR = 16, padT = 16, padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const totals = visible.map((r) => activeSeries.reduce((acc, s) => acc + valueOf(r, s.key), 0));
    const maxVal = Math.max(unit === "L" ? 10 : 0.5, ...totals);
    const niceMax = unit === "L" ? (Math.ceil(maxVal / 500) * 500 || maxVal) : Math.ceil(maxVal * 1.15 * 10) / 10;

    const barStep = plotW / Math.max(1, visible.length);
    const barW = Math.max(7, Math.min(36, barStep * 0.62));

    let svg = `<svg class="ic-svg" viewBox="0 0 ${W} ${H}" width="100%" height="${H}" role="img">`;

    // Horizontal gridlines
    for (let i = 0; i <= 4; i++) {
      const val = (niceMax * i) / 4;
      const y = padT + plotH - (val / niceMax) * plotH;
      svg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(255,255,255,0.065)" stroke-width="1"/>`;
      const lbl = unit === "L"
        ? (val >= 1000 ? `${(val / 1000).toFixed(1)}k` : `${Math.round(val)}`)
        : val.toFixed(1);
      svg += `<text x="${padL - 8}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="#7c8799" font-size="10">${lbl} ${escHtml(unit)}</text>`;
    }

    const labelEvery = Math.max(1, Math.ceil(visible.length / 8));
    visible.forEach((r, idx) => {
      const cx = padL + idx * barStep + barStep / 2;
      const x = cx - barW / 2;
      let yCursor = padT + plotH;
      activeSeries.forEach((s) => {
        const v = valueOf(r, s.key);
        if (v <= 0) return;
        const h = (v / niceMax) * plotH;
        yCursor -= h;
        svg += `<rect x="${x.toFixed(1)}" y="${yCursor.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1.5, h).toFixed(1)}" rx="2" fill="${s.color}" fill-opacity="0.88"/>`;
      });
      if (idx % labelEvery === 0 || idx === visible.length - 1) {
        svg += `<text x="${cx.toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#7c8799" font-size="10">${escHtml(labelOf(r))}</text>`;
      }
    });

    // Brush & crosshair overlays
    svg += `<rect class="ic-brush hidden" x="0" y="${padT}" width="0" height="${plotH}" fill="rgba(241,245,249,0.09)" stroke="rgba(241,245,249,0.35)" stroke-width="1"/>`;
    svg += `<line class="ic-crosshair hidden" x1="0" y1="${padT}" x2="0" y2="${padT + plotH}" stroke="rgba(241,245,249,0.35)" stroke-width="1" stroke-dasharray="3 3"/>`;
    svg += `</svg>`;

    const rangeText = visible.length === 1
      ? fmtShortDay(visible[0].day)
      : `${fmtShortDay(visible[0].day)} – ${fmtShortDay(visible[visible.length - 1].day)}`;
    const zoomFactor = 1 / Math.max(0.01, st.vEnd - st.vStart);

    container.innerHTML =
      buildToolbarHtml(rangeText, zoomFactor, st.vEnd - st.vStart < 0.99, st.vStart > 0.005, st.vEnd < 0.995) +
      `<div class="chart-stage">${svg}<div class="chart-tooltip hidden"></div></div>` +
      buildInteractiveLegendHtml(seriesItems, st.hidden);

    attachChartInteractions(
      container,
      st,
      {
        W, padL, padR, padT, plotW, plotH, minSpan,
        onHover: (frac) => {
          const idx = Math.max(0, Math.min(visible.length - 1, Math.floor(frac * visible.length)));
          const r = visible[idx];
          if (!r) return null;
          const svgX = padL + idx * barStep + barStep / 2;
          let sum = 0;
          const rowsHtml = activeSeries
            .map((s) => {
              const v = valueOf(r, s.key);
              if (v <= 0) return "";
              sum += v;
              const vTxt = unit === "L" ? `${Math.round(v).toLocaleString()} L` : `${v.toFixed(2)} ${unit}`;
              return `<div class="tt-row"><span class="tt-key"><span class="legend-dot" style="background:${s.color}"></span>${escHtml(s.label)}</span><strong>${vTxt}</strong></div>`;
            })
            .filter(Boolean)
            .join("");
          const totalTxt = unit === "L" ? `${Math.round(sum).toLocaleString()} L` : `${sum.toFixed(2)} ${unit}`;
          return {
            svgX,
            html: `<div class="tt-head">${escHtml(fmtShortDay(r.day))}</div>${rowsHtml || '<div class="tt-empty">0</div>'}<div class="tt-total"><span>Total</span><strong>${totalTxt}</strong></div>`
          };
        }
      },
      draw
    );
  }

  draw();
}

function renderWaterBarChart(container, daysList, zoneKeys) {
  const seriesItems = (zoneKeys || []).map((zk) => ({
    key: zk,
    label: `Zone ${zk}`,
    color: ZONE_COLORS[zk] || "#60a5fa"
  }));
  renderInteractiveBarChart(container, {
    id: container ? container.id || "chart-water" : "chart-water",
    rows: daysList || [],
    seriesItems,
    unit: "L",
    valueOf: (r, k) => Number((r.zones && r.zones[k]) || 0),
    labelOf: (r) => fmtShortDay(r.day),
    emptyMsg: "No water delivery records in this range."
  });
}

function renderFertChart(container, breakdownEl, fertData, selectedTypes = null) {
  const byDay = (fertData && fertData.by_day) || [];
  const byType = (fertData && fertData.by_type) || {};
  const allTypes = Object.keys(byType);
  const types = selectedTypes && selectedTypes.size > 0
    ? allTypes.filter((t) => selectedTypes.has(t))
    : allTypes;

  if (types.length === 0) {
    emptyChart(container, "No fertigation events matching current filter.");
    if (breakdownEl) breakdownEl.innerHTML = "";
    return;
  }

  const colorMap = {};
  allTypes.forEach((t, i) => { colorMap[t] = PALETTE[i % PALETTE.length]; });

  const seriesItems = types.map((t) => ({ key: t, label: t, color: colorMap[t] }));

  renderInteractiveBarChart(container, {
    id: container ? container.id || "chart-fert" : "chart-fert",
    rows: byDay,
    seriesItems,
    unit: "kg",
    valueOf: (r, k) => Number((r.types && r.types[k]) || 0),
    labelOf: (r) => fmtShortDay(r.day),
    emptyMsg: "No fertigation events in this range."
  });

  if (breakdownEl) {
    const maxType = Math.max(0.1, ...types.map((t) => Number(byType[t] || 0)));
    breakdownEl.innerHTML = types
      .slice()
      .sort((a, b) => byType[b] - byType[a])
      .map((t) => {
        const pct = Math.min(100, (Number(byType[t]) / maxType) * 100);
        return `
          <div class="bar-row">
            <span>${escHtml(t)}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${pct.toFixed(1)}%;background:${colorMap[t]}"></div></div>
            <strong class="num" style="text-align:right">${Number(byType[t]).toFixed(2)} kg</strong>
          </div>`;
      })
      .join("");
  }
}

// ---------- 2. Interactive Zoomable Time-Series Line / Area Chart (Soil Telemetry) ----------

function renderSoilLineChart(container, series, metricKey, unit, emptyMsg) {
  if (!container) return;
  const valid = (series || []).filter((r) => r[metricKey] !== null && r[metricKey] !== undefined);
  if (valid.length === 0) {
    emptyChart(container, emptyMsg || `No ${metricKey} readings yet.`);
    return;
  }

  const byZone = {};
  const allTimes = [];
  valid.forEach((r) => {
    const z = String(r.zone);
    const t = Date.parse(r.ts);
    if (Number.isNaN(t)) return;
    allTimes.push(t);
    (byZone[z] = byZone[z] || []).push({ t, v: Number(r[metricKey]), ts: r.ts });
  });
  const zoneKeys = Object.keys(byZone).sort((a, b) => Number(a) - Number(b));
  if (zoneKeys.length === 0) {
    emptyChart(container, emptyMsg || "No readings.");
    return;
  }
  zoneKeys.forEach((zk) => byZone[zk].sort((a, b) => a.t - b.t));

  const absMinT = Math.min(...allTimes);
  const absMaxT = Math.max(...allTimes);
  const absSpanT = Math.max(60 * 1000, absMaxT - absMinT);

  const seriesItems = zoneKeys.map((zk) => ({
    key: zk,
    label: zk === "0" ? "MS01 Indicator" : `Zone ${zk}`,
    color: ZONE_COLORS[zk] || "#60a5fa"
  }));

  const st = getChartState(container.id || `soil-${metricKey}`);

  function draw() {
    const winMinT = absMinT + absSpanT * st.vStart;
    const winMaxT = absMinT + absSpanT * st.vEnd;
    const winSpanT = Math.max(60 * 1000, winMaxT - winMinT);
    const activeSeries = seriesItems.filter((s) => !st.hidden.has(s.key));

    // Collect visible values for dynamic Y scaling
    const visVals = [];
    activeSeries.forEach((s) => {
      byZone[s.key].forEach((p) => {
        if (p.t >= winMinT && p.t <= winMaxT) visVals.push(p.v);
      });
    });
    if (visVals.length === 0) {
      activeSeries.forEach((s) => byZone[s.key].forEach((p) => visVals.push(p.v)));
    }

    let minV = visVals.length ? Math.min(...visVals) : 0;
    let maxV = visVals.length ? Math.max(...visVals) : 10;
    if (minV === maxV) {
      minV = Math.max(0, minV - 1);
      maxV = maxV + 1;
    } else {
      const pad = (maxV - minV) * 0.14;
      minV = Math.max(0, minV - pad);
      maxV = maxV + pad;
    }
    const spanV = Math.max(0.01, maxV - minV);

    const W = 720;
    const H = 225;
    const padL = 56, padR = 16, padT = 16, padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const clipId = `ic-clip-${(container.id || metricKey).replace(/[^a-zA-Z0-9_-]/g, "")}`;

    const xOf = (t) => (absMaxT === absMinT ? padL + plotW / 2 : padL + ((t - winMinT) / winSpanT) * plotW);
    const yOf = (v) => padT + plotH - ((v - minV) / spanV) * plotH;

    let defs = `<defs><clipPath id="${clipId}"><rect x="${padL}" y="${padT - 4}" width="${plotW}" height="${plotH + 8}"/></clipPath>`;
    if (activeSeries.length <= 2) {
      activeSeries.forEach((s) => {
        defs += `<linearGradient id="${clipId}-grad-${s.key}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${s.color}" stop-opacity="0.22"/><stop offset="100%" stop-color="${s.color}" stop-opacity="0.0"/></linearGradient>`;
      });
    }
    defs += `</defs>`;

    let svg = `<svg class="ic-svg" viewBox="0 0 ${W} ${H}" width="100%" height="${H}" role="img">${defs}`;

    for (let i = 0; i <= 4; i++) {
      const v = minV + (spanV * i) / 4;
      const y = yOf(v);
      svg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(255,255,255,0.065)" stroke-width="1"/>`;
      svg += `<text x="${padL - 8}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="#7c8799" font-size="10">${v.toFixed(1)} ${escHtml(unit)}</text>`;
    }

    // X-axis ticks (5 evenly spaced timestamps)
    const tickCount = absMaxT === absMinT ? 1 : 5;
    for (let i = 0; i < tickCount; i++) {
      const t = tickCount === 1 ? winMinT : winMinT + (winSpanT * i) / (tickCount - 1);
      const x = xOf(t);
      const lbl = winSpanT < 48 * 3600 * 1000 ? fmtShortTs(t) : fmtShortDay(new Date(t).toISOString().slice(0, 10));
      svg += `<text x="${x.toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#7c8799" font-size="10">${escHtml(lbl)}</text>`;
    }

    svg += `<g clip-path="url(#${clipId})">`;
    activeSeries.forEach((s) => {
      const pts = byZone[s.key];
      if (!pts.length) return;
      const polyPts = pts.map((p) => `${xOf(p.t).toFixed(1)},${yOf(p.v).toFixed(1)}`).join(" ");
      if (pts.length > 1) {
        if (activeSeries.length <= 2) {
          const areaD = `M ${xOf(pts[0].t).toFixed(1)} ${(padT + plotH).toFixed(1)} L ${pts.map((p) => `${xOf(p.t).toFixed(1)} ${yOf(p.v).toFixed(1)}`).join(" L ")} L ${xOf(pts[pts.length - 1].t).toFixed(1)} ${(padT + plotH).toFixed(1)} Z`;
          svg += `<path d="${areaD}" fill="url(#${clipId}-grad-${s.key})"/>`;
        }
        svg += `<polyline fill="none" stroke="${s.color}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round" points="${polyPts}"/>`;
      }
      pts.forEach((p) => {
        if (p.t < winMinT - winSpanT * 0.05 || p.t > winMaxT + winSpanT * 0.05) return;
        svg += `<circle cx="${xOf(p.t).toFixed(1)}" cy="${yOf(p.v).toFixed(1)}" r="2.6" fill="${s.color}" stroke="#0b0e14" stroke-width="1"/>`;
      });
    });
    svg += `</g>`;

    svg += `<rect class="ic-brush hidden" x="0" y="${padT}" width="0" height="${plotH}" fill="rgba(241,245,249,0.09)" stroke="rgba(241,245,249,0.35)" stroke-width="1"/>`;
    svg += `<line class="ic-crosshair hidden" x1="0" y1="${padT}" x2="0" y2="${padT + plotH}" stroke="rgba(241,245,249,0.35)" stroke-width="1" stroke-dasharray="3 3"/>`;
    svg += `</svg>`;

    const rangeText = `${fmtShortDay(new Date(winMinT).toISOString().slice(0, 10))} – ${fmtShortDay(new Date(winMaxT).toISOString().slice(0, 10))}`;
    const zoomFactor = 1 / Math.max(0.01, st.vEnd - st.vStart);

    container.innerHTML =
      buildToolbarHtml(rangeText, zoomFactor, st.vEnd - st.vStart < 0.99, st.vStart > 0.005, st.vEnd < 0.995) +
      `<div class="chart-stage">${svg}<div class="chart-tooltip hidden"></div></div>` +
      buildInteractiveLegendHtml(seriesItems, st.hidden);

    attachChartInteractions(
      container,
      st,
      {
        W, padL, padR, padT, plotW, plotH, minSpan: 0.04,
        onHover: (frac) => {
          const targetT = winMinT + winSpanT * frac;
          const nearest = [];
          let bestT = targetT;
          let bestDist = Infinity;
          activeSeries.forEach((s) => {
            const pts = byZone[s.key];
            if (!pts.length) return;
            let best = pts[0];
            let minD = Math.abs(pts[0].t - targetT);
            for (let i = 1; i < pts.length; i++) {
              const d = Math.abs(pts[i].t - targetT);
              if (d < minD) { minD = d; best = pts[i]; }
            }
            if (minD < winSpanT * 0.25) {
              nearest.push({ s, pt: best });
              if (minD < bestDist) { bestDist = minD; bestT = best.t; }
            }
          });
          if (!nearest.length) return null;
          const svgX = Math.max(padL, Math.min(W - padR, xOf(bestT)));
          const rowsHtml = nearest
            .map(({ s, pt }) => `<div class="tt-row"><span class="tt-key"><span class="legend-dot" style="background:${s.color}"></span>${escHtml(s.label)}</span><strong>${pt.v.toFixed(2)} ${escHtml(unit)}</strong></div>`)
            .join("");
          return {
            svgX,
            html: `<div class="tt-head">${escHtml(fmtShortTs(bestT))} UTC</div>${rowsHtml}`
          };
        }
      },
      draw
    );
  }

  draw();
}
