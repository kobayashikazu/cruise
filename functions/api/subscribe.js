/**
 * Cloudflare Pages Function: /api/subscribe (Port Exit Atlas · 2027 Tariff Change Alert + B2B Advisor Leads)
 * Place at: functions/api/subscribe.js
 * Reuses existing KV namespace binding `PORT_REPORTS_KV` (zero new KV binding required!).
 *
 * Optional Automated Welcome Email (13x higher conversion than manual broadcasts):
 *   Set Cloudflare Pages secret `RESEND_API_KEY` (and optional `ALERT_FROM_EMAIL`) to automatically
 *   email a crisp 2027 Tariff Summary + Dossier / Advisor Pack link upon signup.
 *   Even without RESEND_API_KEY, every subscriber is stored persistently in KV (`alerts:subscribers`).
 *
 * Privacy Guarantee:
 *   GET /api/subscribe returns aggregate counts ONLY (never exposes subscriber emails).
 *   To export subscribers as admin via Wrangler CLI:
 *     npx wrangler kv key get "alerts:subscribers" --namespace-id=<ID> --remote --text > subscribers.json
 */

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const ALLOWED_ROLES = new Set(["cruiser", "travel_advisor"]);
const ALLOWED_PORTS = new Set([
  "all_6", "port-canaveral", "port-everglades", "portmiami",
  "seattle-pier-91", "port-of-galveston", "long-beach-los-angeles"
]);
const RATE_LIMIT_SEC = 10 * 60;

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

async function readSubscribers(env) {
  const raw = await env.PORT_REPORTS_KV.get("alerts:subscribers");
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

async function sendOptionalWelcomeEmail(env, entry) {
  if (!env || !env.RESEND_API_KEY) return false;
  const fromAddr = env.ALERT_FROM_EMAIL || "Port Exit Atlas <alerts@cruise.webmaster-kazu.com>";
  const isAdvisor = entry.role === "travel_advisor";
  const subject = isAdvisor
    ? "Port Exit Atlas — 2027 Cruise Port Tariff Alert + Advisor Handout Info"
    : "Port Exit Atlas — You're on the 2027 US Cruise Port Tariff Alert";
  const textBody = isAdvisor
    ? [
        "Thanks for joining the Port Exit Atlas 2027 Tariff Alert (Travel Advisor list).",
        "",
        "Key 2027 tariff shifts already audited (Dec 16, 2026):",
        "- PortMiami: $28/day county, $35/day Garage AA/B (7-night = 8 days = $224-$280; no debit cards; lost ticket up to $275).",
        "- Port Canaveral: $20/day + tax (7-night = 8 days = $160+; card only; gates open 10 AM; CT6 East garage watch).",
        "- Luggage Valet: Confirmed only at Seattle (FREE Port Valet, >=11:00 AM) and Port Everglades (paid ~$29/pp, >=11:20 AM).",
        "",
        "Need client-ready 1-page handouts for all 6 US homeports?",
        "- Single-Advisor Commercial License ($49): https://payhip.com/b/3sQ5q",
        "- Free 6-Port Audits & Open Data: https://cruise.webmaster-kazu.com/for-travel-agents/",
        "",
        "We email quarterly or when an official port tariff changes. Reply STOP anytime to unsubscribe."
      ].join("\n")
    : [
        "Thanks for joining the Port Exit Atlas 2027 Cruise Port Tariff Change Alert.",
        "",
        "Three verified numbers to remember for 2027 sailings (audited Dec 16, 2026):",
        "1. 7-night cruises bill 8 calendar parking days ($160+ at Port Canaveral; $224-$280 at PortMiami).",
        "2. Official 8-day parking beats round-trip Uber/Lyft only at 40+ mile ports (Port Canaveral 0.74x, Galveston 0.84x).",
        "3. Only Seattle (FREE Port Valet) and Port Everglades (paid ~$29/pp) confirm ship-to-airport Luggage Valet.",
        "",
        "Free tools & offline printable checklists:",
        "- Interactive Same-Day Flight Calculator: https://cruise.webmaster-kazu.com/",
        "- US 6-Port Printable Bundle PDF ($19 · Best Value): https://payhip.com/b/MS0oX",
        "- Port Canaveral Single-Port PDF ($9): https://payhip.com/b/dHWSc",
        "",
        "Zero spam — quarterly tariff updates only. Reply STOP anytime to unsubscribe."
      ].join("\n");

  try {
    const resp = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.RESEND_API_KEY}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        from: fromAddr,
        to: [entry.email],
        subject,
        text: textBody
      })
    });
    return resp.ok;
  } catch {
    return false;
  }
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

export async function onRequestGet({ env }) {
  if (!env || !env.PORT_REPORTS_KV) {
    return jsonResp({
      kv_bound: false,
      total_subscribers: 0,
      travel_advisors: 0
    }, 200, "public, max-age=120");
  }
  const list = await readSubscribers(env);
  const advisors = list.filter((s) => s.role === "travel_advisor").length;
  return jsonResp({
    kv_bound: true,
    total_subscribers: list.length,
    travel_advisors: advisors
  }, 200, "public, max-age=120");
}

export async function onRequestPost({ request, env }) {
  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResp({ error: "Invalid JSON payload" }, 400);
  }

  const email = cleanText(body.email, 120).toLowerCase();
  if (!EMAIL_RE.test(email)) {
    return jsonResp({ error: "Please enter a valid email address." }, 400);
  }

  const role = ALLOWED_ROLES.has(String(body.role || "cruiser").toLowerCase())
    ? String(body.role || "cruiser").toLowerCase()
    : "cruiser";
  const portInterest = ALLOWED_PORTS.has(String(body.port_interest || "all_6").toLowerCase())
    ? String(body.port_interest || "all_6").toLowerCase()
    : "all_6";
  const sourcePage = cleanText(body.source_page || "/", 80);
  const agencyNote = cleanText(body.note || "", 180);

  if (!env || !env.PORT_REPORTS_KV) {
    return jsonResp({
      saved: false,
      kv_bound: false,
      role,
      message: "Alert form received locally (bind PORT_REPORTS_KV in Cloudflare Pages to persist subscribers)."
    }, 202);
  }

  const ip = request.headers.get("CF-Connecting-IP") || "anon";
  const rlKey = `rl:sub:${ip}`;
  if (await env.PORT_REPORTS_KV.get(rlKey)) {
    return jsonResp({ error: "Please wait a few minutes before submitting another signup." }, 429);
  }

  const existing = await readSubscribers(env);
  const already = existing.find((s) => s.email === email);
  const nowIso = new Date().toISOString();

  if (already) {
    already.role = role;
    already.port_interest = portInterest;
    already.updated_at = nowIso;
    if (agencyNote) already.note = agencyNote;
    await env.PORT_REPORTS_KV.put("alerts:subscribers", JSON.stringify(existing));
    await env.PORT_REPORTS_KV.put(rlKey, "1", { expirationTtl: RATE_LIMIT_SEC });
    return jsonResp({
      saved: true,
      kv_bound: true,
      duplicate: true,
      role,
      message: "You're already subscribed — updated your 2027 alert preferences!"
    }, 200);
  }

  const entry = {
    email,
    role,
    port_interest: portInterest,
    source_page: sourcePage,
    note: agencyNote,
    created_at: nowIso
  };
  existing.push(entry);
  await env.PORT_REPORTS_KV.put("alerts:subscribers", JSON.stringify(existing));
  await env.PORT_REPORTS_KV.put(rlKey, "1", { expirationTtl: RATE_LIMIT_SEC });

  const welcomed = await sendOptionalWelcomeEmail(env, entry);

  return jsonResp({
    saved: true,
    kv_bound: true,
    duplicate: false,
    welcome_sent: welcomed,
    role,
    message: role === "travel_advisor"
      ? "Subscribed to quarterly Advisor Tariff Alerts! Check /dossiers/ or /for-travel-agents/ for instant client-handout licenses."
      : "Subscribed to the 2027 Cruise Port Tariff Change Alert (quarterly updates only, zero spam)."
  }, 201);
}
