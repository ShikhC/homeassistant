/* Interactive Surveyed Moradabad Farm Map (derived directly from docs/land-layout.svg)
 * Visual language:
 * - Idle / non-targeted zones: live soil moisture gradient (Dry terracotta/amber -> Optimal emerald -> Wet blue)
 *   with solid dot for dedicated/fresh S2108 sensor vs "~avg" for farm average.
 * - Active run targeted zones (clipped animated moving water waves inside exact zone polygons):
 *     * queued:      empty basin with very low (~8%) moving water rippling at the bottom
 *     * in_progress: moving water rising smoothly bottom-to-top matching live water/time progress
 *     * done:        100% filled moving water rippling across the full zone + checkmark
 * - Viewer/Tenant role: unassigned zones are masked/hatched with zero data exposed.
 * - Admin role: House & Pump Room glows with live pump/fault health and opens hydraulics sheet on tap.
 */

const FARM_ZONES_GEO = {
  1: {
    // Z1 straddles the road (Z1b NW strip + Z1a SE strip), one valve, both fill together!
    strips: [
      {
        id: "z1b",
        d: "M265.8 243.0 L247.8 265.7 L136.4 176.8 L155.1 154.6 L265.8 243.0 Z",
        minY: 154.6,
        maxY: 265.7,
        lx: 201,
        ly: 210
      },
      {
        id: "z1a",
        d: "M270.4 246.7 L382.0 335.7 L362.5 358.7 L251.6 270.2 L270.4 246.7 Z",
        minY: 246.7,
        maxY: 358.7,
        lx: 317,
        ly: 303
      }
    ],
    primaryLabel: { x: 317, y: 303 },
    secondaryLabel: { x: 201, y: 210 }
  },
  2: {
    strips: [
      {
        id: "z2",
        d: "M251.6 270.2 L362.5 358.7 L324.0 404.2 L214.5 316.8 L251.6 270.2 Z",
        minY: 270.2,
        maxY: 404.2,
        lx: 290,
        ly: 338
      }
    ],
    primaryLabel: { x: 290, y: 338 }
  },
  3: {
    strips: [
      {
        id: "z3",
        d: "M136.4 176.8 L247.8 265.7 L211.2 311.5 L98.6 221.6 L136.4 176.8 Z",
        minY: 176.8,
        maxY: 311.5,
        lx: 173,
        ly: 244
      }
    ],
    primaryLabel: { x: 173, y: 244 }
  },
  4: {
    strips: [
      {
        id: "z4",
        d: "M185.3 362.7 L192.6 353.6 L188.0 349.9 L214.5 316.8 L324.0 404.2 L284.7 450.6 L175.4 363.4 L179.6 358.2 L180.7 359.1 L185.3 362.7 Z",
        minY: 316.8,
        maxY: 450.6,
        lx: 251,
        ly: 386
      }
    ],
    primaryLabel: { x: 251, y: 386 }
  },
  5: {
    strips: [
      {
        id: "z5",
        d: "M176.1 355.4 L176.1 355.5 L60.0 267.4 L98.6 221.6 L211.2 311.5 L183.4 346.3 L176.1 355.4 Z",
        minY: 221.6,
        maxY: 355.5,
        lx: 134,
        ly: 290
      }
    ],
    primaryLabel: { x: 134, y: 290 }
  },
  6: {
    strips: [
      {
        id: "z6",
        d: "M138.0 410.7 L175.4 363.4 L284.7 450.6 L245.3 497.1 L138.0 410.7 Z",
        minY: 363.4,
        maxY: 497.1,
        lx: 211,
        ly: 430
      }
    ],
    primaryLabel: { x: 211, y: 430 }
  }
};

function humidityColor(pct, dryPct = 22, wetPct = 50) {
  if (pct === null || pct === undefined || Number.isNaN(Number(pct))) {
    return { fill: "rgba(100, 116, 139, 0.30)", stroke: "#64748b" };
  }
  const v = Number(pct);
  const mid = (dryPct + wetPct) / 2;
  // Color stops: Dry terracotta-amber (#ea580c / #f59e0b) -> Optimal emerald (#10b981) -> Wet blue (#0284c7)
  let r, g, b;
  if (v <= dryPct) {
    // Very dry -> deep warm orange-red
    const t = Math.max(0, Math.min(1, v / Math.max(dryPct, 1)));
    r = Math.round(220 + (245 - 220) * t);
    g = Math.round(72 + (140 - 72) * t);
    b = Math.round(38 + (24 - 38) * t);
  } else if (v <= mid) {
    // Dry -> Optimal emerald
    const t = (v - dryPct) / Math.max(mid - dryPct, 1);
    r = Math.round(245 + (16 - 245) * t);
    g = Math.round(158 + (185 - 158) * t);
    b = Math.round(24 + (129 - 24) * t);
  } else if (v <= wetPct) {
    // Optimal emerald -> Moist teal-blue
    const t = (v - mid) / Math.max(wetPct - mid, 1);
    r = Math.round(16 + (14 - 16) * t);
    g = Math.round(185 + (165 - 185) * t);
    b = Math.round(129 + (233 - 129) * t);
  } else {
    // Wet / saturated -> deep sky/ocean blue
    r = 2;
    g = 132;
    b = 199;
  }
  return {
    fill: `rgba(${r}, ${g}, ${b}, 0.50)`,
    stroke: `rgb(${Math.min(255, r + 35)}, ${Math.min(255, g + 35)}, ${Math.min(255, b + 35)})`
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

function renderFarmMap(container, farm, user, onSelectZone, onSelectPumpRoom) {
  if (!container || !farm) return;
  const allowed = new Set(user.allowed_zones || [1, 2, 3, 4, 5, 6]);
  const zoneSoil = farm.zone_soil || {};
  const activeRun = farm.active_run || null;
  const isFert = Boolean(activeRun && activeRun.has_fertigation);

  // Map targeted zones in active cycle
  const runByZone = {};
  if (activeRun && Array.isArray(activeRun.zones)) {
    activeRun.zones.forEach((rz) => {
      runByZone[Number(rz.zone)] = rz;
    });
  }

  // Pump Room status glow (interactive for Admin)
  const hasFault = farm.fault && farm.fault !== "none" && farm.fault !== "unknown";
  const pumpFill = hasFault ? "#ef4444" : farm.pump_running ? "#10b981" : farm.filter_needs_cleaning ? "#f59e0b" : "#475569";
  const pumpStroke = hasFault ? "#fca5a5" : farm.pump_running ? "#6ee7b7" : "#94a3b8";
  const isAdmin = user.role === "admin";

  // Build clipPaths for every strip
  let defs = `
    <defs>
      <pattern id="map-hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <line x1="0" y1="0" x2="0" y2="7" stroke="#64748b" stroke-width="1" stroke-opacity="0.45"/>
      </pattern>
      <pattern id="map-locked" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
        <line x1="0" y1="0" x2="0" y2="8" stroke="#475569" stroke-width="1.2" stroke-opacity="0.35"/>
      </pattern>
      <linearGradient id="water-grad-clean" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.88"/>
        <stop offset="100%" stop-color="#0369a1" stop-opacity="0.92"/>
      </linearGradient>
      <linearGradient id="water-grad-fert" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#2dd4bf" stop-opacity="0.90"/>
        <stop offset="55%" stop-color="#0d9488" stop-opacity="0.90"/>
        <stop offset="100%" stop-color="#b45309" stop-opacity="0.72"/>
      </linearGradient>
  `;
  for (let z = 1; z <= 6; z++) {
    for (const s of FARM_ZONES_GEO[z].strips) {
      defs += `<clipPath id="clip-${s.id}"><path d="${s.d}"/></clipPath>`;
    }
  }
  defs += `</defs>`;

  let zonesSvg = "";
  for (let z = 1; z <= 6; z++) {
    const geo = FARM_ZONES_GEO[z];
    const isAllowed = allowed.has(z);
    const soil = zoneSoil[String(z)] || {};
    const rz = runByZone[z] || null;

    if (!isAllowed) {
      // Masked / locked zone for Viewer (Tenant)
      for (const s of geo.strips) {
        zonesSvg += `<path d="${s.d}" fill="rgba(15,23,42,0.55)" stroke="#334155" stroke-width="1"/>`;
        zonesSvg += `<path d="${s.d}" fill="url(#map-locked)" stroke="none"/>`;
      }
      zonesSvg += `<text x="${geo.primaryLabel.x}" y="${geo.primaryLabel.y}" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">Z${z}</text>`;
      continue;
    }

    const clsExtra = rz ? `map-zone map-zone-${rz.status}` : "map-zone";
    zonesSvg += `<g class="${clsExtra}" data-zone="${z}" role="button" tabindex="0" aria-label="Zone ${z}">`;

    if (rz) {
      // Zone IS targeted in the current active cycle: render clipped moving water!
      const isDone = rz.status === "done";
      const isQueued = rz.status === "queued";
      const zoneHasFert = Boolean(isFert && Number(rz.fert_target || 0) > 0);
      const pct = isDone ? 100 : isQueued ? 0 : Math.max(0, Math.min(100, Number(rz.progress_pct || 0)));
      const fillFrac = isDone ? 1.05 : isQueued ? 0.11 : 0.11 + 0.89 * (pct / 100);
      const waterGrad = zoneHasFert ? "url(#water-grad-fert)" : "url(#water-grad-clean)";
      const backWaveCol = zoneHasFert ? "rgba(251, 191, 36, 0.34)" : "rgba(125, 211, 252, 0.38)";
      const borderCol = isDone ? "#34d399" : isQueued ? "#64748b" : zoneHasFert ? "#2dd4bf" : "#38bdf8";

      for (const s of geo.strips) {
        const span = s.maxY - s.minY;
        const yWater = s.maxY - span * fillFrac;
        const amp = isQueued ? 2.6 : isDone ? 3.2 : 4.2;
        const waveA = buildWavePath(yWater, s.maxY + 12, amp, 48, 0, 520);
        const waveB = buildWavePath(yWater + 2.5, s.maxY + 12, amp * 0.85, 56, -40, 560);

        // Empty basin background (darker for queued / unfilled upper portion)
        zonesSvg += `<path d="${s.d}" fill="rgba(15, 23, 42, 0.72)" stroke="${borderCol}" stroke-width="${rz.status === "in_progress" ? 2.2 : 1.5}"/>`;
        // Clipped moving water waves
        zonesSvg += `<g clip-path="url(#clip-${s.id})">`;
        zonesSvg += `<path class="water-wave-back" d="${waveB}" fill="${backWaveCol}"/>`;
        zonesSvg += `<path class="water-wave-front" d="${waveA}" fill="${waterGrad}"/>`;
        if (isDone) {
          // Subtle moving shimmer lines across full zone
          zonesSvg += `<path class="water-wave-back" d="${buildWavePath(s.minY + span * 0.35, s.minY + span * 0.42, 2.5, 44, 0, 520)}" fill="rgba(255,255,255,0.12)"/>`;
          zonesSvg += `<path class="water-wave-front" d="${buildWavePath(s.minY + span * 0.65, s.minY + span * 0.72, 2.5, 52, -20, 540)}" fill="rgba(255,255,255,0.10)"/>`;
        }
        zonesSvg += `</g>`;
        // Re-stroke outline crisply above clipped fill
        zonesSvg += `<path d="${s.d}" fill="none" stroke="${borderCol}" stroke-width="${rz.status === "in_progress" ? 2.2 : 1.4}"/>`;
      }

      // Zone overlay text for active cycle
      const subText = isDone
        ? (zoneHasFert ? `✓ ${Number(rz.fert_target || 0).toFixed(1)}${rz.fert_unit || "kg"}` : "✓ Full")
        : isQueued
          ? (zoneHasFert ? `Queued · ${Number(rz.fert_target).toFixed(1)}${rz.fert_unit || "kg"}` : "Queued")
          : (zoneHasFert
              ? `${Number(rz.fert_done || 0).toFixed(1)}/${Number(rz.fert_target || 0).toFixed(1)}${rz.fert_unit || "kg"}`
              : `${Math.round(pct)}%`);

      zonesSvg += `
        <text x="${geo.primaryLabel.x}" y="${geo.primaryLabel.y - 5}" text-anchor="middle" fill="#ffffff" font-size="13" font-weight="800" class="map-lbl-shadow">Z${z}</text>
        <text x="${geo.primaryLabel.x}" y="${geo.primaryLabel.y + 10}" text-anchor="middle" fill="#f8fafc" font-size="10.5" font-weight="700" class="map-lbl-shadow">${escHtml(subText)}</text>
      `;
      if (geo.secondaryLabel) {
        zonesSvg += `<text x="${geo.secondaryLabel.x}" y="${geo.secondaryLabel.y + 4}" text-anchor="middle" fill="#f8fafc" font-size="11" font-weight="800" class="map-lbl-shadow">Z1</text>`;
      }
    } else {
      // Idle OR non-targeted zone in current cycle -> keep showing live soil humidity gradient!
      const hc = humidityColor(soil.moisture_pct, soil.dry_pct ?? 22, soil.wet_pct ?? 50);
      for (const s of geo.strips) {
        zonesSvg += `<path d="${s.d}" fill="${hc.fill}" stroke="${hc.stroke}" stroke-width="1.35"/>`;
      }
      const mText = soil.moisture_pct !== null && soil.moisture_pct !== undefined
        ? (soil.is_override ? `${Math.round(soil.moisture_pct)}% ●` : `~${Math.round(soil.moisture_pct)}%`)
        : "--%";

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

  const svg = `
    <svg viewBox="42 36 435 480" width="100%" class="farm-map-svg" role="img" aria-label="Surveyed Farm Irrigation Map">
      ${defs}
      <!-- Outer 10.1-acre plot boundary -->
      <path d="M217.4 50.0 L460.0 243.6 L245.3 497.1 L138.0 410.7 L179.6 358.2 L60.0 267.4 L199.8 101.6 L177.3 77.0 L217.4 50.0 Z"
            fill="rgba(15, 23, 42, 0.35)" stroke="#64748b" stroke-width="1.4"/>

      <!-- Tenant non-drip NE land -->
      <path d="M298.6 269.2 L321.2 241.0 L292.9 218.4 L345.7 152.4 L460.0 243.6 L382.0 335.7 L298.6 269.2 Z"
            fill="url(#map-hatch)" stroke="#475569" stroke-width="0.9"/>
      <path d="M155.1 154.6 L199.8 101.6 L177.3 77.0 L217.4 50.0 L341.1 148.7 L265.8 243.0 L155.1 154.6 Z"
            fill="url(#map-hatch)" stroke="#475569" stroke-width="0.9"/>
      <text x="382" y="246" text-anchor="middle" fill="#64748b" font-size="10.5" font-weight="600">Non-Drip</text>
      <text x="242" y="144" text-anchor="middle" fill="#64748b" font-size="10.5" font-weight="600">Non-Drip</text>

      <!-- Road & turning area -->
      <path d="M345.7 152.4 L188.0 349.9 L192.6 353.6 L185.3 362.7 L180.7 359.1 L179.6 358.2 L176.1 355.4 L183.4 346.3 L341.1 148.7 L345.7 152.4 Z"
            fill="rgba(148, 163, 184, 0.38)" stroke="none"/>

      <!-- Six Surveyed Drip Zones -->
      ${zonesSvg}

      <!-- House & Pump / Control Room -->
      <g class="${isAdmin ? "map-pump-room" : ""}" id="map-pump-room" ${isAdmin ? 'role="button" tabindex="0"' : ""}>
        <path d="M298.6 269.2 L321.2 241.0 L292.9 218.4 L270.4 246.7 L298.6 269.2 Z"
              fill="${pumpFill}" fill-opacity="0.9" stroke="${pumpStroke}" stroke-width="${hasFault ? 2.4 : 1.5}"/>
        <text x="296" y="242" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="800">PUMP</text>
        <text x="296" y="252" text-anchor="middle" fill="#e2e8f0" font-size="7.5" font-weight="700">${hasFault ? "FAULT" : farm.pump_running ? "ON" : "ROOM"}</text>
      </g>

      <!-- Gate & North indicator -->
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
      if (onSelectZone) onSelectZone(z);
    });
  });

  if (isAdmin && onSelectPumpRoom) {
    const pr = container.querySelector("#map-pump-room");
    if (pr) pr.addEventListener("click", () => onSelectPumpRoom());
  }
}
