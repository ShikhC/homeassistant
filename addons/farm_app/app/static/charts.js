/* Zero-dependency offline SVG charts for Water, Fertigation, and Soil analytics */

const ZONE_COLORS = {
  "0": "#94a3b8",
  "1": "#0ea5e9",
  "2": "#10b981",
  "3": "#d97706",
  "4": "#6366f1",
  "5": "#14b8a6",
  "6": "#ec4899"
};

const PALETTE = [
  "#10b981", "#0ea5e9", "#d97706", "#6366f1", "#14b8a6",
  "#e11d48", "#8b5cf6", "#84cc16", "#f97316", "#3b82f6"
];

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

function emptyChart(container, msg) {
  container.innerHTML = `<div class="muted" style="padding:28px 8px;text-align:center;">${escHtml(msg)}</div>`;
}

function renderWaterBarChart(container, daysList, zoneKeys) {
  if (!daysList || daysList.length === 0) {
    emptyChart(container, "No water delivery records in this range.");
    return;
  }
  const W = 680;
  const H = 220;
  const padL = 52, padR = 14, padT = 16, padB = 34;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const maxVal = Math.max(10, ...daysList.map((d) => Number(d.total_litres || 0)));
  const niceMax = Math.ceil(maxVal / 500) * 500 || maxVal;
  const barStep = plotW / daysList.length;
  const barW = Math.max(8, Math.min(34, barStep * 0.68));

  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="220" role="img" aria-label="Water delivered chart">`;

  // Gridlines
  for (let i = 0; i <= 4; i++) {
    const val = (niceMax * i) / 4;
    const y = padT + plotH - (val / niceMax) * plotH;
    svg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(255,255,255,0.07)" stroke-width="1"/>`;
    const lbl = val >= 1000 ? `${(val / 1000).toFixed(1)}k` : `${Math.round(val)}`;
    svg += `<text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="#8b95a5" font-size="10">${lbl} L</text>`;
  }

  const labelEvery = Math.max(1, Math.ceil(daysList.length / 8));
  daysList.forEach((d, idx) => {
    const x = padL + idx * barStep + (barStep - barW) / 2;
    let yCursor = padT + plotH;
    zoneKeys.forEach((zk) => {
      const v = Number((d.zones && d.zones[zk]) || 0);
      if (v <= 0) return;
      const h = (v / niceMax) * plotH;
      yCursor -= h;
      const color = ZONE_COLORS[zk] || "#38bdf8";
      svg += `<rect x="${x.toFixed(1)}" y="${yCursor.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, h).toFixed(1)}" rx="2" fill="${color}"><title>${d.day} Zone ${zk}: ${v.toFixed(0)} L</title></rect>`;
    });
    if (idx % labelEvery === 0 || idx === daysList.length - 1) {
      svg += `<text x="${(x + barW / 2).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#8ea4c8" font-size="10">${shortDate(d.day)}</text>`;
    }
  });
  svg += "</svg>";

  const legend = zoneKeys
    .map((zk) => `<span class="legend-item"><span class="legend-dot" style="background:${ZONE_COLORS[zk] || "#38bdf8"}"></span>Zone ${zk}</span>`)
    .join("");
  container.innerHTML = svg + `<div class="chart-legend">${legend}</div>`;
}

function renderFertChart(container, breakdownEl, fertData) {
  const byDay = (fertData && fertData.by_day) || [];
  const byType = (fertData && fertData.by_type) || {};
  const types = Object.keys(byType);

  if (types.length === 0) {
    emptyChart(container, "No fertigation events in this range.");
    breakdownEl.innerHTML = "";
    return;
  }

  const colorMap = {};
  types.forEach((t, i) => { colorMap[t] = PALETTE[i % PALETTE.length]; });

  const W = 680;
  const H = 210;
  const padL = 46, padR = 14, padT = 16, padB = 34;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const dayTotals = byDay.map((d) => Object.values(d.types || {}).reduce((a, b) => a + Number(b || 0), 0));
  const maxVal = Math.max(1, ...dayTotals);
  const niceMax = Math.ceil(maxVal * 1.15);
  const barStep = plotW / Math.max(1, byDay.length);
  const barW = Math.max(10, Math.min(38, barStep * 0.62));

  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="210" role="img" aria-label="Fertigation by type chart">`;
  for (let i = 0; i <= 4; i++) {
    const val = (niceMax * i) / 4;
    const y = padT + plotH - (val / niceMax) * plotH;
    svg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(255,255,255,0.07)" stroke-width="1"/>`;
    svg += `<text x="${padL - 7}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="#8b95a5" font-size="10">${val.toFixed(1)} kg</text>`;
  }

  const labelEvery = Math.max(1, Math.ceil(byDay.length / 8));
  byDay.forEach((d, idx) => {
    const x = padL + idx * barStep + (barStep - barW) / 2;
    let yCursor = padT + plotH;
    types.forEach((t) => {
      const v = Number((d.types && d.types[t]) || 0);
      if (v <= 0) return;
      const h = (v / niceMax) * plotH;
      yCursor -= h;
      svg += `<rect x="${x.toFixed(1)}" y="${yCursor.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, h).toFixed(1)}" rx="2" fill="${colorMap[t]}"><title>${d.day} ${t}: ${v.toFixed(2)} kg</title></rect>`;
    });
    if (idx % labelEvery === 0 || idx === byDay.length - 1) {
      svg += `<text x="${(x + barW / 2).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#8ea4c8" font-size="10">${shortDate(d.day)}</text>`;
    }
  });
  svg += "</svg>";

  const legend = types
    .map((t) => `<span class="legend-item"><span class="legend-dot" style="background:${colorMap[t]}"></span>${escHtml(t)}</span>`)
    .join("");
  container.innerHTML = svg + `<div class="chart-legend">${legend}</div>`;

  // Horizontal breakdown bars by fertiliser type
  const maxType = Math.max(0.1, ...types.map((t) => Number(byType[t] || 0)));
  breakdownEl.innerHTML = types
    .sort((a, b) => byType[b] - byType[a])
    .map((t) => {
      const pct = Math.min(100, (Number(byType[t]) / maxType) * 100);
      return `
        <div class="bar-row">
          <span>${escHtml(t)}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${pct.toFixed(1)}%;background:${colorMap[t]}"></div></div>
          <strong style="text-align:right">${Number(byType[t]).toFixed(2)} kg</strong>
        </div>`;
    })
    .join("");
}

function renderSoilLineChart(container, series, metricKey, unit, emptyMsg) {
  const valid = (series || []).filter((r) => r[metricKey] !== null && r[metricKey] !== undefined);
  if (valid.length === 0) {
    emptyChart(container, emptyMsg || `No ${metricKey} readings yet.`);
    return;
  }

  // Group by zone
  const byZone = {};
  const times = [];
  valid.forEach((r) => {
    const z = String(r.zone);
    const t = Date.parse(r.ts);
    if (Number.isNaN(t)) return;
    times.push(t);
    (byZone[z] = byZone[z] || []).push({ t, v: Number(r[metricKey]), ts: r.ts });
  });
  const zoneKeys = Object.keys(byZone).sort((a, b) => Number(a) - Number(b));
  if (zoneKeys.length === 0) {
    emptyChart(container, emptyMsg || "No readings.");
    return;
  }

  const minT = Math.min(...times);
  const maxT = Math.max(...times);
  const spanT = Math.max(1, maxT - minT);

  const vals = valid.map((r) => Number(r[metricKey]));
  let minV = Math.min(...vals);
  let maxV = Math.max(...vals);
  if (minV === maxV) {
    minV = Math.max(0, minV - 1);
    maxV = maxV + 1;
  } else {
    const pad = (maxV - minV) * 0.12;
    minV = Math.max(0, minV - pad);
    maxV = maxV + pad;
  }
  const spanV = Math.max(0.01, maxV - minV);

  const W = 680;
  const H = 200;
  const padL = 52, padR = 16, padT = 16, padB = 32;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const xOf = (t) => (maxT === minT ? padL + plotW / 2 : padL + ((t - minT) / spanT) * plotW);
  const yOf = (v) => padT + plotH - ((v - minV) / spanV) * plotH;

  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="200" role="img" aria-label="Soil ${metricKey} chart">`;
  for (let i = 0; i <= 4; i++) {
    const v = minV + (spanV * i) / 4;
    const y = yOf(v);
    svg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(255,255,255,0.07)" stroke-width="1"/>`;
    svg += `<text x="${padL - 7}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="#8b95a5" font-size="10">${v.toFixed(1)} ${escHtml(unit)}</text>`;
  }

  // Time labels (start, mid, end)
  const ticks = maxT === minT ? [minT] : [minT, minT + spanT / 2, maxT];
  ticks.forEach((t) => {
    const dStr = new Date(t).toISOString().slice(5, 10);
    svg += `<text x="${xOf(t).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#8ea4c8" font-size="10">${dStr}</text>`;
  });

  zoneKeys.forEach((zk) => {
    const pts = byZone[zk].sort((a, b) => a.t - b.t);
    const color = ZONE_COLORS[zk] || "#38bdf8";
    const poly = pts.map((p) => `${xOf(p.t).toFixed(1)},${yOf(p.v).toFixed(1)}`).join(" ");
    if (pts.length > 1) {
      svg += `<polyline fill="none" stroke="${color}" stroke-width="2.2" points="${poly}"/>`;
    }
    pts.forEach((p) => {
      const zName = zk === "0" ? "MS01" : `Zone ${zk}`;
      svg += `<circle cx="${xOf(p.t).toFixed(1)}" cy="${yOf(p.v).toFixed(1)}" r="3.2" fill="${color}"><title>${p.ts.slice(0, 16)} ${zName}: ${p.v.toFixed(2)} ${unit}</title></circle>`;
    });
  });

  svg += "</svg>";
  const legend = zoneKeys
    .map((zk) => `<span class="legend-item"><span class="legend-dot" style="background:${ZONE_COLORS[zk] || "#38bdf8"}"></span>${zk === "0" ? "MS01 Indicator" : "Zone " + zk}</span>`)
    .join("");
  container.innerHTML = svg + `<div class="chart-legend">${legend}</div>`;
}
