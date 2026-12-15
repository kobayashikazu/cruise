/**
 * Cloudflare Pages Function: /api/reports (Port Exit Atlas v2 · 3-Timestamp + 2-Track KV)
 * Place at: functions/api/reports.js
 * Bind a Cloudflare KV namespace named `PORT_REPORTS_KV` in Cloudflare Pages settings.
 *
 * Strictly separates two tracks:
 *   1. Cruiser Disembarkation Timestamps & Wait Reports -> `port:rider:{port}` (30-day rolling stats)
 *      - Captures the 3 real disembarkation clocks:
 *        (1) walked_off_time (HH:MM), (2) bags_in_hand_time (HH:MM), (3) vehicle_departed_time (HH:MM)
 *      - Plus debark_method (self_assist | standard_tag | priority_suite | luggage_valet), transfer mode, wait_min, walk_min
 *      - Small-sample honesty: n == 0 -> no live data; 1 <= n < 5 -> Reference Only (raw counts, NO % or P75/P90); n >= 5 -> P50/P75/P90 + %
 *   2. Port Facility, Garage & Accessibility Friction Logs -> `port:facility:{port}` (30-day counts)
 *      - Garage billing/signage trap, shuttle held until full, WAV access gap, Luggage Valet contradiction
 *      - NEVER emits % occurrence rates (avoids complaint selection-bias distortion)
 */

const ALLOWED_PORTS = new Set([
  "port-canaveral", "port-everglades", "portmiami",
  "seattle-pier-91", "port-of-galveston", "long-beach-los-angeles"
]);

const ALLOWED_DEBARK = new Set(["self_assist", "standard_tag", "priority_suite", "luggage_valet"]);
const ALLOWED_MODES = new Set([
  "shared_shuttle", "cruise_coach", "private_suv", "rideshare", "taxi", "wav_accessible",
  "official_garage", "offsite_parking", "rail_transit"
]);
const ALLOWED_OUTCOMES = new Set([
  "smooth", "shuttle_held_full", "long_wait", "surge_shock", "curb_confusion", "valet_conflict"
]);
const ALLOWED_FACILITY_ISSUES = new Set([
  "garage_billing_signage", "shuttle_held_full", "rideshare_gridlock",
  "luggage_valet_conflict", "wav_access_gap", "other_facility"
]);

const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/;
const WINDOW_MS = 30 * 24 * 60 * 60 * 1000;
const RATE_LIMIT_SEC = 15 * 60;

function jsonResp(payload, status = 200, cacheControl = "no-store") {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": cacheControl,
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type"
    }
  });
}

function cleanText(raw, maxLen) {
  if (raw === undefined || raw === null) return "";
  return String(raw).replace(/[<>]/g, "").replace(/\s+/g, " ").trim().slice(0, maxLen);
}

function cleanTime(raw) {
  const s = cleanText(raw, 5);
  return TIME_RE.test(s) ? s : "";
}

function minutesBetween(t1, t2) {
  if (!t1 || !t2) return null;
  const [h1, m1] = t1.split(":").map(Number);
  const [h2, m2] = t2.split(":").map(Number);
  const diff = (h2 * 60 + m2) - (h1 * 60 + m1);
  return diff >= 0 && diff <= 360 ? diff : null;
}

function optionalNum(v, maxVal) {
  if (v === undefined || v === null || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) && n >= 0 && n <= maxVal ? Math.round(n * 10) / 10 : null;
}

function percentile(sortedNums, p) {
  if (!sortedNums.length) return null;
  if (sortedNums.length === 1) return sortedNums[0];
  const idx = (sortedNums.length - 1) * p;
  const lo = Math.floor(idx), hi = Math.ceil(idx);
  return Math.round((sortedNums[lo] + (sortedNums[hi] - sortedNums[lo]) * (idx - lo)) * 10) / 10;
}

function aggregateRiderByMode(reports, nowMs) {
  const recent = reports.filter((r) => nowMs - r.ts <= WINDOW_MS);
  const grouped = {};
  for (const r of recent) {
    if (!grouped[r.mode]) grouped[r.mode] = [];
    grouped[r.mode].push(r);
  }
  const summary = {};
  for (const [mode, list] of Object.entries(grouped)) {
    const waits = list.map((r) => r.wait_min).filter((v) => typeof v === "number" && Number.isFinite(v)).sort((a, b) => a - b);
    const shipToCar = list.map((r) => r.ship_to_depart_min).filter((v) => typeof v === "number" && Number.isFinite(v)).sort((a, b) => a - b);
    const n = list.length;
    const nWait = waits.length;
    const trendReliable = n >= 5;
    const tailReliable = nWait >= 5;
    const issueCount = list.filter((r) => r.outcome !== "smooth").length;
    const latestTs = Math.max(...list.map((r) => r.ts));

    summary[mode] = {
      tier: "B",
      window_days: 30,
      n,
      n_wait: nWait,
      trend_reliable: trendReliable,
      tail_reliable: tailReliable,
      median_wait_min: nWait >= 1 ? percentile(waits, 0.5) : null,
      p75_wait_min: tailReliable ? percentile(waits, 0.75) : null,
      p90_wait_min: tailReliable ? percentile(waits, 0.90) : null,
      median_ship_to_depart_min: shipToCar.length >= 1 ? percentile(shipToCar, 0.5) : null,
      issue_count: issueCount,
      issue_rate_pct: trendReliable ? Math.round((issueCount / n) * 100) : null,
      latest_age_min: Math.max(0, Math.round((nowMs - latestTs) / 60000))
    };
  }
  return summary;
}

function aggregateFacility(reports, nowMs) {
  const recent = reports.filter((r) => nowMs - r.ts <= WINDOW_MS);
  const byType = {
    garage_billing_signage: 0,
    shuttle_held_full: 0,
    rideshare_gridlock: 0,
    luggage_valet_conflict: 0,
    wav_access_gap: 0,
    other_facility: 0
  };
  for (const r of recent) {
    if (byType[r.issue_type] !== undefined) byType[r.issue_type] += 1;
  }
  const latestTs = recent.length ? Math.max(...recent.map((r) => r.ts)) : null;
  return {
    window_days: 30,
    n_total: recent.length,
    by_type: byType,
    recent_logs: recent.slice(-6).reverse().map((r) => ({
      date: new Date(r.ts).toISOString().slice(0, 10),
      terminal: r.terminal || "Unspecified terminal",
      issue_type: r.issue_type,
      note: r.note || ""
    })),
    latest_age_min: latestTs !== null ? Math.max(0, Math.round((nowMs - latestTs) / 60000)) : null,
    bias_note: "Counts reflect cruiser facility submissions only—never port-wide occurrence percentages."
  };
}

async function readKVList(env, key) {
  const raw = await env.PORT_REPORTS_KV.get(key);
  return raw ? JSON.parse(raw) : [];
}

export async function onRequestOptions() {
  return new Response(null, {
    status: 204,
    headers: {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type"
    }
  });
}

export async function onRequestGet({ request, env }) {
  const url = new URL(request.url);
  const port = (url.searchParams.get("port") || "port-canaveral").toLowerCase();
  if (!ALLOWED_PORTS.has(port)) {
    return jsonResp({ error: "Unsupported port" }, 400);
  }
  const nowMs = Date.now();
  if (!env || !env.PORT_REPORTS_KV) {
    return jsonResp({
      port,
      kv_bound: false,
      window_days: 30,
      modes: {},
      facility: aggregateFacility([], nowMs),
      note: "PORT_REPORTS_KV not bound yet; client uses local browser storage fallback."
    }, 200, "public, max-age=60");
  }
  const [riderList, facilityList] = await Promise.all([
    readKVList(env, `port:rider:${port}`),
    readKVList(env, `port:facility:${port}`)
  ]);
  return jsonResp({
    port,
    kv_bound: true,
    window_days: 30,
    generated_at: new Date(nowMs).toISOString(),
    modes: aggregateRiderByMode(riderList, nowMs),
    facility: aggregateFacility(facilityList, nowMs)
  }, 200, "public, max-age=60, s-maxage=300");
}

export async function onRequestPost({ request, env }) {
  let body;
  try { body = await request.json(); } catch { return jsonResp({ error: "Invalid JSON" }, 400); }

  const track = String(body.track || "rider").toLowerCase();
  const port = String(body.port || "").toLowerCase();
  if (!ALLOWED_PORTS.has(port)) return jsonResp({ error: "Invalid port" }, 400);
  if (track !== "rider" && track !== "facility") return jsonResp({ error: "Invalid track" }, 400);

  const terminal = cleanText(body.terminal, 40);
  const note = cleanText(body.note, 180);
  const nowMs = Date.now();

  if (track === "facility") {
    const issueType = String(body.issue_type || "").toLowerCase();
    if (!ALLOWED_FACILITY_ISSUES.has(issueType)) return jsonResp({ error: "Invalid issue_type" }, 400);
    if (!env || !env.PORT_REPORTS_KV) {
      return jsonResp({ saved: false, kv_bound: false, track: "facility" }, 202);
    }
    const ip = request.headers.get("CF-Connecting-IP") || "anon";
    const rlKey = `rl:facility:${ip}:${port}:${issueType}`;
    if (await env.PORT_REPORTS_KV.get(rlKey)) {
      return jsonResp({ error: "Rate limited: 1 facility report per issue type every 15m." }, 429);
    }
    const existing = await readKVList(env, `port:facility:${port}`);
    const trimmed = existing.filter((r) => nowMs - r.ts <= WINDOW_MS).slice(-999);
    trimmed.push({ ts: nowMs, terminal, issue_type: issueType, note });
    await env.PORT_REPORTS_KV.put(`port:facility:${port}`, JSON.stringify(trimmed), { expirationTtl: 86400 * 35 });
    await env.PORT_REPORTS_KV.put(rlKey, "1", { expirationTtl: RATE_LIMIT_SEC });
    return jsonResp({ saved: true, kv_bound: true, track: "facility", port, facility: aggregateFacility(trimmed, nowMs) }, 201);
  }

  const debarkMethod = String(body.debark_method || "self_assist").toLowerCase();
  const mode = String(body.mode || "shared_shuttle").toLowerCase();
  const outcome = String(body.outcome || "smooth").toLowerCase();
  if (!ALLOWED_DEBARK.has(debarkMethod) || !ALLOWED_MODES.has(mode) || !ALLOWED_OUTCOMES.has(outcome)) {
    return jsonResp({ error: "Invalid debark_method, mode, or outcome" }, 400);
  }

  const walkedOff = cleanTime(body.walked_off_time);
  const bagsInHand = cleanTime(body.bags_in_hand_time);
  const vehicleDeparted = cleanTime(body.vehicle_departed_time);
  const computedWait = minutesBetween(bagsInHand, vehicleDeparted);
  const shipToDepart = minutesBetween(walkedOff, vehicleDeparted);
  const waitMin = optionalNum(body.wait_min, 180) ?? computedWait;
  const walkMin = optionalNum(body.walk_min, 60);

  if (!env || !env.PORT_REPORTS_KV) {
    return jsonResp({ saved: false, kv_bound: false, track: "rider" }, 202);
  }
  const ip = request.headers.get("CF-Connecting-IP") || "anon";
  const rlKey = `rl:rider:${ip}:${port}:${mode}`;
  if (await env.PORT_REPORTS_KV.get(rlKey)) {
    return jsonResp({ error: "Rate limited: 1 cruiser report per transfer mode every 15m." }, 429);
  }
  const existing = await readKVList(env, `port:rider:${port}`);
  const trimmed = existing.filter((r) => nowMs - r.ts <= WINDOW_MS).slice(-999);
  trimmed.push({
    ts: nowMs,
    debark_method: debarkMethod,
    mode,
    outcome,
    walked_off_time: walkedOff,
    bags_in_hand_time: bagsInHand,
    vehicle_departed_time: vehicleDeparted,
    wait_min: waitMin,
    ship_to_depart_min: shipToDepart,
    walk_min: walkMin,
    terminal,
    note
  });
  await env.PORT_REPORTS_KV.put(`port:rider:${port}`, JSON.stringify(trimmed), { expirationTtl: 86400 * 35 });
  await env.PORT_REPORTS_KV.put(rlKey, "1", { expirationTtl: RATE_LIMIT_SEC });

  return jsonResp({ saved: true, kv_bound: true, track: "rider", port, modes: aggregateRiderByMode(trimmed, nowMs) }, 201);
}
