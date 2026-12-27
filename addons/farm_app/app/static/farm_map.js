/* Interactive Surveyed Moradabad Farm Map (derived directly from docs/land-layout.svg)
 * Supports BOTH:
 *  - Default 6-Zone view (Z1..Z6, 0.393 ha each)
 *  - Optional 12-Subzone view (Z1a/Z1b .. Z6a/Z6b, 0.20 ha each) — auto-enabled on any zone
 *    that is running a single subzone (a or b) in the active cycle, or toggled manually!
 * Active-cycle water-fill animations (clipped moving SVG waves):
 *  - queued:      empty translucent basin with very low (~11%) moving water rippling at the bottom
 *  - in_progress: moving water rising bottom-to-top matching live Litres or Time progress
 *  - done:        100% filled moving water rippling across the whole zone/subzone + checkmark
 *  - non-targeted: preserves live soil humidity color gradient
 */

const FARM_ZONES_GEO = {
  1: {
    whole: [
      { id: "z1b", d: "M265.8 243.0 L247.8 265.7 L136.4 176.8 L155.1 154.6 L265.8 243.0 Z", minY: 154.6, maxY: 265.7 },
      { id: "z1a", d: "M270.4 246.7 L382.0 335.7 L362.5 358.7 L251.6 270.2 L270.4 246.7 Z", minY: 246.7, maxY: 358.7 }
    ],
    a: { id: "z1a", d: "M270.4 246.7 L382.0 335.7 L362.5 358.7 L251.6 270.2 L270.4 246.7 Z", minY: 246.7, maxY: 358.7, lx: 317, ly: 303 },
    b: { id: "z1b", d: "M265.8 243.0 L247.8 265.7 L136.4 176.8 L155.1 154.6 L265.8 243.0 Z", minY: 154.6, maxY: 265.7, lx: 201, ly: 210 },
    primaryLabel: { x: 317, y: 303 },
    secondaryLabel: { x: 201, y: 210 }
  },
  2: {
    whole: [
      { id: "z2w", d: "M251.6 270.2 L362.5 358.7 L324.0 404.2 L214.5 316.8 L251.6 270.2 Z", minY: 270.2, maxY: 404.2 }
    ],
    a: { id: "z2a", d: "M251.6 270.2 L307.1 314.5 L269.3 360.5 L214.5 316.8 Z", minY: 270.2, maxY: 360.5, lx: 261, ly: 316 },
    b: { id: "z2b", d: "M307.1 314.5 L362.5 358.7 L324.0 404.2 L269.3 360.5 Z", minY: 314.5, maxY: 404.2, lx: 316, ly: 359 },
    primaryLabel: { x: 290, y: 338 }
  },
  3: {
    whole: [
      { id: "z3w", d: "M136.4 176.8 L247.8 265.7 L211.2 311.5 L98.6 221.6 L136.4 176.8 Z", minY: 176.8, maxY: 311.5 }
    ],
    a: { id: "z3a", d: "M192.1 221.3 L247.8 265.7 L211.2 311.5 L154.9 266.6 Z", minY: 221.3, maxY: 311.5, lx: 201, ly: 266 },
    b: { id: "z3b", d: "M136.4 176.8 L192.1 221.3 L154.9 266.6 L98.6 221.6 Z", minY: 176.8, maxY: 266.6, lx: 145, ly: 222 },
    primaryLabel: { x: 173, y: 244 }
  },
  4: {
    whole: [
      { id: "z4w", d: "M185.3 362.7 L192.6 353.6 L188.0 349.9 L214.5 316.8 L324.0 404.2 L284.7 450.6 L175.4 363.4 L179.6 358.2 L180.7 359.1 L185.3 362.7 Z", minY: 316.8, maxY: 450.6 }
    ],
    a: { id: "z4a", d: "M214.5 316.8 L269.3 360.5 L230.1 407.0 L175.4 363.4 L179.6 358.2 L185.3 362.7 L192.6 353.6 L188.0 349.9 Z", minY: 316.8, maxY: 407.0, lx: 224, ly: 362 },
    b: { id: "z4b", d: "M269.3 360.5 L324.0 404.2 L284.7 450.6 L230.1 407.0 Z", minY: 360.5, maxY: 450.6, lx: 277, ly: 406 },
    primaryLabel: { x: 251, y: 386 }
  },
  5: {
    whole: [
      { id: "z5w", d: "M176.1 355.4 L176.1 355.5 L60.0 267.4 L98.6 221.6 L211.2 311.5 L183.4 346.3 L176.1 355.4 Z", minY: 221.6, maxY: 355.5 }
    ],
    a: { id: "z5a", d: "M154.9 266.6 L211.2 311.5 L183.4 346.3 L176.1 355.4 L118.1 311.5 Z", minY: 266.6, maxY: 355.4, lx: 166, ly: 311 },
    b: { id: "z5b", d: "M98.6 221.6 L154.9 266.6 L118.1 311.5 L60.0 267.4 Z", minY: 221.6, maxY: 311.5, lx: 108, ly: 267 },
    primaryLabel: { x: 134, y: 290 }
  },
  6: {
    whole: [
      { id: "z6w", d: "M138.0 410.7 L175.4 363.4 L284.7 450.6 L245.3 497.1 L138.0 410.7 Z", minY: 363.4, maxY: 497.1 }
    ],
    a: { id: "z6a", d: "M175.4 363.4 L230.1 407.0 L191.7 453.9 L138.0 410.7 Z", minY: 363.4, maxY: 453.9, lx: 184, ly: 409 },
    b: { id: "z6b", d: "M230.1 407.0 L284.7 450.6 L245.3 497.1 L191.7 453.9 Z", minY: 407.0, maxY: 497.1, lx: 238, ly: 452 },
    primaryLabel: { x: 211, y: 430 }
  }
};

function humidityColor(pct, dryPct = 22, wetPct = 50) {
  if (pct === null || pct === undefined || Number.isNaN(Number(pct))) {
    return { fill: "rgba(100, 116, 139, 0.24)", stroke: "#475569" };
  }
  const v = Number(pct);
  const mid = (dryPct + wetPct) / 2;
  let r, g, b;
  if (v <= dryPct) {
    // Dry warm clay/ochre (#9a3412 -> #b45309)
    const t = Math.max(0, Math.min(1, v / Math.max(dryPct, 1)));
    r = Math.round(154 + (180 - 154) * t);
    g = Math.round(52 + (83 - 52) * t);
    b = Math.round(18 + (9 - 18) * t);
  } else if (v <= mid) {
    // Ochre -> botanical olive-emerald (#b45309 -> #0d9488)
    const t = (v - dryPct) / Math.max(mid - dryPct, 1);
    r = Math.round(180 + (13 - 180) * t);
    g = Math.round(83 + (148 - 83) * t);
    b = Math.round(9 + (136 - 9) * t);
  } else if (v <= wetPct) {
    // Deep teal -> calm steel cerulean (#0d9488 -> #0284c7)
    const t = (v - mid) / Math.max(wetPct - mid, 1);
    r = Math.round(13 + (2 - 13) * t);
    g = Math.round(148 + (132 - 148) * t);
    b = Math.round(136 + (199 - 136) * t);
  } else {
    r = 3; g = 105; b = 161;
  }
  return {
    fill: `rgba(${r}, ${g}, ${b}, 0.44)`,
    stroke: `rgba(${Math.min(255, r + 55)}, ${Math.min(255, g + 55)}, ${Math.min(255, b + 55)}, 0.85)`
  };
}

function buildWavePath(yTop, bottomY, amp, period, startX, width) {
  let d = `M ${startX} ${yTop.toFixed(1)}`;
  const half = period / 2;
  let x = startX;
  let up = true;
  while (x < startX + width) {
    const cx = x + half / 2;
    const cy = up ? yTop - amp : yTop + amp;
    const nx = x + half;
    d += ` Q ${cx.toFixed(1)} ${cy.toFixed(1)}, ${nx.toFixed(1)} ${yTop.toFixed(1)}`;
    x = nx;
    up = !up;
  }
  d += ` L ${(startX + width).toFixed(1)} ${(bottomY + 20).toFixed(1)} L ${startX} ${(bottomY + 20).toFixed(1)} Z`;
  return d;
}

function renderActiveFillStrip(strip, rz, isFert) {
  const isDone = rz.status === "done";
  const isQueued = rz.status === "queued";
  const zoneHasFert = Boolean(isFert && Number(rz.fert_target || 0) > 0);
  const pct = isDone ? 100 : isQueued ? 0 : Math.max(0, Math.min(100, Number(rz.progress_pct || 0)));
  const fillFrac = isDone ? 1.05 : isQueued ? 0.11 : 0.11 + 0.89 * (pct / 100);
  const waterGrad = zoneHasFert ? "url(#water-grad-fert)" : "url(#water-grad-clean)";
  const backWaveCol = zoneHasFert ? "rgba(251, 191, 36, 0.34)" : "rgba(125, 211, 252, 0.38)";
  const borderCol = isDone ? "#34d399" : isQueued ? "#64748b" : zoneHasFert ? "#2dd4bf" : "#38bdf8";

  const span = strip.maxY - strip.minY;
  const yWater = strip.maxY - span * fillFrac;
  const amp = isQueued ? 2.4 : isDone ? 3.0 : 4.0;
  const waveA = buildWavePath(yWater, strip.maxY + 12, amp, 48, 0, 520);
  const waveB = buildWavePath(yWater + 2.5, strip.maxY + 12, amp * 0.85, 56, -40, 560);

  let out = `<path d="${strip.d}" fill="rgba(15, 23, 42, 0.72)" stroke="${borderCol}" stroke-width="${rz.status === "in_progress" ? 2.1 : 1.4}"/>`;
  out += `<g clip-path="url(#clip-${strip.id})">`;
  out += `<path class="water-wave-back" d="${waveB}" fill="${backWaveCol}"/>`;
  out += `<path class="water-wave-front" d="${waveA}" fill="${waterGrad}"/>`;
  if (isDone) {
    out += `<path class="water-wave-back" d="${buildWavePath(strip.minY + span * 0.35, strip.minY + span * 0.42, 2.4, 44, 0, 520)}" fill="rgba(255,255,255,0.12)"/>`;
    out += `<path class="water-wave-front" d="${buildWavePath(strip.minY + span * 0.65, strip.minY + span * 0.72, 2.4, 52, -20, 540)}" fill="rgba(255,255,255,0.10)"/>`;
  }
  out += `</g>`;
  out += `<path d="${strip.d}" fill="none" stroke="${borderCol}" stroke-width="${rz.status === "in_progress" ? 2.1 : 1.3}"/>`;
  return out;
}

function activeSubLabel(rz, isFert) {
  const isDone = rz.status === "done";
  const isQueued = rz.status === "queued";
  const zoneHasFert = Boolean(isFert && Number(rz.fert_target || 0) > 0);
  const pct = isDone ? 100 : isQueued ? 0 : Math.max(0, Math.min(100, Number(rz.progress_pct || 0)));
  if (isDone) return zoneHasFert ? `✓ ${Number(rz.fert_target || 0).toFixed(1)}${rz.fert_unit || "kg"}` : "✓ Full";
  if (isQueued) return zoneHasFert ? `Q·${Number(rz.fert_target).toFixed(1)}${rz.fert_unit || "kg"}` : "Queued";
  return zoneHasFert ? `${Number(rz.fert_done || 0).toFixed(1)}/${Number(rz.fert_target || 0).toFixed(1)}${rz.fert_unit || "kg"}` : `${Math.round(pct)}%`;
}

function renderFarmMap(container, farm, user, onSelectZone, onSelectPumpRoom, showSubzones = false) {
  if (!container || !farm) return;
  const allowed = new Set(user.allowed_zones || [1, 2, 3, 4, 5, 6]);
  const zoneSoil = farm.zone_soil || {};
  const activeRun = farm.active_run || null;
  const isFert = Boolean(activeRun && activeRun.has_fertigation);

  // Organize active run targets per zone & subzone (both / a / b)
  const runMap = {};
  if (activeRun && Array.isArray(activeRun.zones)) {
    activeRun.zones.forEach((rz) => {
      const z = Number(rz.zone);
      const sub = (rz.subzone || "both").toLowerCase();
      runMap[z] = runMap[z] || {};
      runMap[z][sub] = rz;
    });
  }

  const hasFault = farm.fault && farm.fault !== "none" && farm.fault !== "unknown";
  const pumpFill = hasFault ? "#b91c1c" : farm.pump_running ? "#15803d" : farm.filter_needs_cleaning ? "#b45309" : "#334155";
  const pumpStroke = hasFault ? "#f87171" : farm.pump_running ? "#4ade80" : "#64748b";
  const isAdmin = user.role === "admin";

  // Build clipPaths for whole AND subzone polygons
  let defs = `
    <defs>
      <pattern id="map-hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <line x1="0" y1="0" x2="0" y2="7" stroke="#475569" stroke-width="0.9" stroke-opacity="0.38"/>
      </pattern>
      <pattern id="map-locked" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
        <line x1="0" y1="0" x2="0" y2="8" stroke="#334155" stroke-width="1" stroke-opacity="0.35"/>
      </pattern>
      <linearGradient id="water-grad-clean" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#0ea5e9" stop-opacity="0.82"/>
        <stop offset="100%" stop-color="#075985" stop-opacity="0.90"/>
      </linearGradient>
      <linearGradient id="water-grad-fert" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#14b8a6" stop-opacity="0.84"/>
        <stop offset="55%" stop-color="#0f766e" stop-opacity="0.88"/>
        <stop offset="100%" stop-color="#92400e" stop-opacity="0.72"/>
      </linearGradient>
  `;
  const addedClips = new Set();
  for (let z = 1; z <= 6; z++) {
    const geo = FARM_ZONES_GEO[z];
    for (const s of [...geo.whole, geo.a, geo.b]) {
      if (!addedClips.has(s.id)) {
        addedClips.add(s.id);
        defs += `<clipPath id="clip-${s.id}"><path d="${s.d}"/></clipPath>`;
      }
    }
  }
  defs += `</defs>`;

  let zonesSvg = "";
  for (let z = 1; z <= 6; z++) {
    const geo = FARM_ZONES_GEO[z];
    const isAllowed = allowed.has(z);
    const soil = zoneSoil[String(z)] || {};
    const zRun = runMap[z] || {};
    const hasIndividualSub = Boolean(zRun.a || zRun.b);

    if (!isAllowed) {
      for (const s of geo.whole) {
        zonesSvg += `<path d="${s.d}" fill="rgba(15,23,42,0.55)" stroke="#334155" stroke-width="1"/>`;
        zonesSvg += `<path d="${s.d}" fill="url(#map-locked)" stroke="none"/>`;
      }
      zonesSvg += `<text x="${geo.primaryLabel.x}" y="${geo.primaryLabel.y}" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">Z${z}</text>`;
      continue;
    }

    const hasSplitCrop = Boolean(
      soil.crop_a !== undefined && soil.crop_b !== undefined &&
      String(soil.crop_a || "").trim().toLowerCase() !== String(soil.crop_b || "").trim().toLowerCase()
    );
    const renderSplit = showSubzones || hasIndividualSub || hasSplitCrop;
    const hc = humidityColor(soil.moisture_pct, soil.dry_pct ?? 22, soil.wet_pct ?? 50);
    const mText = soil.moisture_pct !== null && soil.moisture_pct !== undefined
      ? (soil.is_override ? `${Math.round(soil.moisture_pct)}% ●` : `~${Math.round(soil.moisture_pct)}%`)
      : "--%";

    if (renderSplit) {
      // Render Z{z}a and Z{z}b individually!
      for (const subKey of ["a", "b"]) {
        const strip = geo[subKey];
        const rz = zRun[subKey] || zRun.both || null;
        zonesSvg += `<g class="map-zone" data-zone="${z}" data-subzone="${subKey}" role="button" tabindex="0" aria-label="Zone ${z}${subKey}">`;
        if (rz) {
          zonesSvg += renderActiveFillStrip(strip, rz, isFert);
          zonesSvg += `
            <text x="${strip.lx}" y="${strip.ly - 4}" text-anchor="middle" fill="#ffffff" font-size="11.5" font-weight="800" class="map-lbl-shadow">Z${z}${subKey}</text>
            <text x="${strip.lx}" y="${strip.ly + 9}" text-anchor="middle" fill="#f8fafc" font-size="9.2" font-weight="700" class="map-lbl-shadow">${escHtml(activeSubLabel(rz, isFert))}</text>
          `;
        } else {
          zonesSvg += `<path d="${strip.d}" fill="${hc.fill}" stroke="${hc.stroke}" stroke-width="1.25"/>`;
          zonesSvg += `
            <text x="${strip.lx}" y="${strip.ly - 4}" text-anchor="middle" fill="#ffffff" font-size="11.5" font-weight="800" class="map-lbl-shadow">Z${z}${subKey}</text>
            <text x="${strip.lx}" y="${strip.ly + 9}" text-anchor="middle" fill="#e2e8f0" font-size="9.2" font-weight="700" class="map-lbl-shadow">${escHtml(mText)}</text>
          `;
        }
        zonesSvg += `</g>`;
      }
    } else {
      // Default 6-zone clean view
      const rz = zRun.both || null;
      zonesSvg += `<g class="map-zone" data-zone="${z}" data-subzone="both" role="button" tabindex="0" aria-label="Zone ${z}">`;
      if (rz) {
        for (const s of geo.whole) {
          zonesSvg += renderActiveFillStrip(s, rz, isFert);
        }
        zonesSvg += `
          <text x="${geo.primaryLabel.x}" y="${geo.primaryLabel.y - 5}" text-anchor="middle" fill="#ffffff" font-size="13" font-weight="800" class="map-lbl-shadow">Z${z}</text>
          <text x="${geo.primaryLabel.x}" y="${geo.primaryLabel.y + 10}" text-anchor="middle" fill="#f8fafc" font-size="10.5" font-weight="700" class="map-lbl-shadow">${escHtml(activeSubLabel(rz, isFert))}</text>
        `;
        if (geo.secondaryLabel) {
          zonesSvg += `<text x="${geo.secondaryLabel.x}" y="${geo.secondaryLabel.y + 4}" text-anchor="middle" fill="#f8fafc" font-size="11" font-weight="800" class="map-lbl-shadow">Z1</text>`;
        }
      } else {
        for (const s of geo.whole) {
          zonesSvg += `<path d="${s.d}" fill="${hc.fill}" stroke="${hc.stroke}" stroke-width="1.35"/>`;
        }
        zonesSvg += `
          <text x="${geo.primaryLabel.x}" y="${geo.primaryLabel.y - 5}" text-anchor="middle" fill="#ffffff" font-size="13" font-weight="800" class="map-lbl-shadow">Z${z}</text>
          <text x="${geo.primaryLabel.x}" y="${geo.primaryLabel.y + 10}" text-anchor="middle" fill="#e2e8f0" font-size="10.5" font-weight="700" class="map-lbl-shadow">${escHtml(mText)}</text>
        `;
        if (geo.secondaryLabel) {
          zonesSvg += `<text x="${geo.secondaryLabel.x}" y="${geo.secondaryLabel.y + 4}" text-anchor="middle" fill="#ffffff" font-size="11" font-weight="800" class="map-lbl-shadow">Z1</text>`;
        }
      }
      zonesSvg += `</g>`;
    }
  }

  const svg = `
    <svg viewBox="42 36 435 480" width="100%" class="farm-map-svg" role="img" aria-label="Surveyed Farm Irrigation Map">
      ${defs}
      <path d="M217.4 50.0 L460.0 243.6 L245.3 497.1 L138.0 410.7 L179.6 358.2 L60.0 267.4 L199.8 101.6 L177.3 77.0 L217.4 50.0 Z"
            fill="rgba(15, 23, 42, 0.35)" stroke="#64748b" stroke-width="1.4"/>
      <path d="M298.6 269.2 L321.2 241.0 L292.9 218.4 L345.7 152.4 L460.0 243.6 L382.0 335.7 L298.6 269.2 Z"
            fill="url(#map-hatch)" stroke="#475569" stroke-width="0.9"/>
      <path d="M155.1 154.6 L199.8 101.6 L177.3 77.0 L217.4 50.0 L341.1 148.7 L265.8 243.0 L155.1 154.6 Z"
            fill="url(#map-hatch)" stroke="#475569" stroke-width="0.9"/>
      <text x="382" y="246" text-anchor="middle" fill="#64748b" font-size="10.5" font-weight="600">Non-Drip</text>
      <text x="242" y="144" text-anchor="middle" fill="#64748b" font-size="10.5" font-weight="600">Non-Drip</text>

      <path d="M345.7 152.4 L188.0 349.9 L192.6 353.6 L185.3 362.7 L180.7 359.1 L179.6 358.2 L176.1 355.4 L183.4 346.3 L341.1 148.7 L345.7 152.4 Z"
            fill="rgba(148, 163, 184, 0.38)" stroke="none"/>

      ${zonesSvg}

      <g class="${isAdmin ? "map-pump-room" : ""}" id="map-pump-room" ${isAdmin ? 'role="button" tabindex="0"' : ""}>
        <path d="M298.6 269.2 L321.2 241.0 L292.9 218.4 L270.4 246.7 L298.6 269.2 Z"
              fill="${pumpFill}" fill-opacity="0.9" stroke="${pumpStroke}" stroke-width="${hasFault ? 2.4 : 1.5}"/>
        <text x="296" y="242" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="800">PUMP</text>
        <text x="296" y="252" text-anchor="middle" fill="#e2e8f0" font-size="7.5" font-weight="700">${hasFault ? "FAULT" : farm.pump_running ? "ON" : "ROOM"}</text>
      </g>

      <circle cx="343.4" cy="150.5" r="3.5" fill="#fbbf24"/>
      <text x="353" y="144" fill="#cbd5e1" font-size="10" font-weight="700">Gate</text>
      <line x1="68" y1="104" x2="68" y2="72" stroke="#94a3b8" stroke-width="1.6"/>
      <polygon points="68,66 63,76 73,76" fill="#94a3b8"/>
      <text x="68" y="60" text-anchor="middle" fill="#cbd5e1" font-size="11" font-weight="800">N</text>
    </svg>
  `;

  container.innerHTML = svg;

  container.querySelectorAll(".map-zone").forEach((el) => {
    el.addEventListener("click", () => {
      const z = Number(el.getAttribute("data-zone"));
      const sub = el.getAttribute("data-subzone") || "both";
      if (onSelectZone) onSelectZone(z, sub);
    });
  });

  if (isAdmin && onSelectPumpRoom) {
    const pr = container.querySelector("#map-pump-room");
    if (pr) pr.addEventListener("click", () => onSelectPumpRoom());
  }
}
