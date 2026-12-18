#!/usr/bin/env python3
"""
Port Exit Atlas (v2) — Zero-Dependency SSG Builder & Quality Gate (Cloudflare Pages)
Rebuilt from the 2026-12-16 Deep-Dive Audit:
- Monetization T0: Direct Payhip PDF Dossiers ($9 single port / $19 6-port / $12 P4 WAV / $49-$99 P5 Agent License)
- High-Value Target Pages: /accessibility/ (P4 Neutral Audit) + /for-travel-agents/ (P5 B2B) + /dossiers/ (Payhip Hub)
- Printable Ready-to-Sell Dossier HTML: dist/dossiers/port-canaveral-dossier-2026-12.html (Print -> Save as PDF for Payhip)
- Accurate 2026 Port Math: Port Canaveral $20/day + tax (8-day = $160+, card-only, 10 AM gates), PortMiami Oct 2026 hike ($28-$35/day, no debit, $275 lost ticket)
- Strict Guardrails F1-F4 + G1-G5 enforced by automated Anti-Doorway, Anti-Fear-Mongering & XML Quality Gates
- Open Curb Data Specification (CDS 1.1)-aligned CSV & JSON export
"""

import csv
import html
import io
import itertools
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "ports_data.json"
DIST_DIR = BASE_DIR / "dist"
ROOT_INDEX_SRC = BASE_DIR / "index.html"

MIN_UNIQUE_WORDS_PORT = 200
MAX_JACCARD_SIMILARITY = 0.25

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HTTPS_URL_RE = re.compile(r"^https://[^\s]+$")

# Guardrail G4 (Anti-fear-mongering) + v2 Correction Guard
FORBIDDEN_COPY_PATTERNS = [
    re.compile(r"you will miss your flight unless", re.IGNORECASE),
    re.compile(r"don't get stranded without buying", re.IGNORECASE),
    re.compile(r"guaranteed to save you from missing", re.IGNORECASE),
    re.compile(r"post on cruise critic", re.IGNORECASE),
]

REQUIRED_PORT_FIELDS = [
    "slug", "code", "name", "state", "airport_code", "airport_name",
    "parking_daily_usd", "parking_billing_rule", "lost_ticket_max",
    "verified_date", "official_source_name", "official_source_url",
    "seo_title", "h1", "meta_description", "quick_answer", "quick_check",
    "terminal_layout", "parking_audit", "shuttle_and_rideshare",
    "luggage_and_debarkation_tips", "timeline_steps", "transport_options",
    "suitability", "dossier_ref", "map_config", "faqs",
]

ROBOTS_INDEX = "index, follow, max-image-preview:large"
ROBOTS_NOINDEX = "noindex, follow"

CRITICAL_CSS = """
:root{--bg:#f8fafc;--card:#ffffff;--ink:#0f172a;--muted:#475569;--line:#e2e8f0;--accent:#0b5d7a;--accent-soft:#ecfeff;--ta-bg:#dcfce7;--ta-ink:#166534;--tb-bg:#e0f2fe;--tb-ink:#075985;--tc-bg:#fef3c7;--tc-ink:#92400e;--td-bg:#fee2e2;--td-ink:#991b1b;}
*{box-sizing:border-box}
.skip-link{position:absolute;left:-9999px;top:auto;width:1px;height:1px;overflow:hidden}.skip-link:focus{position:fixed;left:12px;top:12px;width:auto;height:auto;padding:8px 14px;background:#0b2538;color:#fff;z-index:9999;border-radius:6px;font-weight:700}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;background:var(--bg);color:var(--ink);line-height:1.65}
header{background:#0b2538;color:#fff;padding:14px 20px}
header nav{max-width:1080px;margin:0 auto;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between}
header nav .links{display:flex;flex-wrap:wrap;gap:13px;align-items:center}
header a{color:#e2e8f0;text-decoration:none;font-size:13.5px}
header a:hover{color:#fff;text-decoration:underline}
header a.brand{font-weight:800;color:#fff;font-size:16px}
main{max-width:1080px;margin:0 auto;padding:24px 20px 64px}
.crumb{font-size:13px;color:var(--muted);margin-bottom:12px}
.crumb a{color:var(--accent);text-decoration:none}
h1{font-size:clamp(25px,3.8vw,35px);line-height:1.2;margin:0 0 10px}
h2{font-size:21px;margin:32px 0 12px;border-bottom:1px solid var(--line);padding-bottom:6px}
h3{font-size:16.5px;margin:14px 0 6px}
.meta{font-size:13px;color:var(--muted);margin-bottom:16px}
.badge{display:inline-block;font-size:11.5px;font-weight:700;padding:3px 9px;border-radius:999px;margin:0 6px 4px 0}
.tier-a{background:var(--ta-bg);color:var(--ta-ink)}
.tier-b{background:var(--tb-bg);color:var(--tb-ink)}
.tier-c{background:var(--tc-bg);color:var(--tc-ink)}
.tier-d{background:var(--td-bg);color:var(--td-ink)}
.answer-box{background:var(--accent-soft);border-left:4px solid var(--accent);padding:15px 18px;border-radius:8px;margin:16px 0}
.answer-box strong{display:block;font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--accent);margin-bottom:4px}
.quick-check{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin:14px 0 20px}
.qc-item{background:var(--card);border:1px solid var(--line);border-top:3px solid var(--accent);border-radius:9px;padding:11px 13px;font-size:13px}
.qc-item strong{display:block;font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--accent);margin-bottom:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:14px;margin:14px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
.card a{color:var(--accent);font-weight:600;text-decoration:none}
.card a:hover{text-decoration:underline}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden;margin:14px 0;font-size:13.5px}
th,td{padding:10px 11px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#f1f5f9;font-weight:600}
.cta{display:inline-block;background:var(--accent);color:#fff;padding:9px 15px;border-radius:8px;text-decoration:none;font-weight:600;margin-top:8px}
.cta:hover{opacity:.92}
.cta-sec{display:inline-block;border:1px solid var(--accent);background:#fff;color:var(--accent);padding:8px 14px;border-radius:8px;text-decoration:none;font-weight:600;margin-top:8px}
.cta-sec:hover{background:var(--accent-soft)}
.firewall-box{background:#fffbeb;border:1px solid #fde68a;border-left:4px solid #d97706;padding:15px 17px;border-radius:9px;margin:20px 0}
.dossier-card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px 18px;display:flex;flex-direction:column;justify-content:space-between}
.dossier-price{font-size:24px;font-weight:800;color:#0b2538;margin:4px 0}
.port-map-sec{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 16px;margin:18px 0}
.port-map-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px}
.port-map-head h2{margin:0;border:none;padding:0;font-size:18px}
.port-map-wrap{position:relative;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:#e2e8f0;height:350px}
#portMap{width:100%;height:350px}
.port-map-tools{position:absolute;top:10px;right:10px;z-index:450;display:flex;gap:6px}
.port-map-tools button{border:1px solid #cbd5e1;background:rgba(255,255,255,.94);color:#0f172a;padding:5px 9px;border-radius:7px;font-size:12px;font-weight:600;cursor:pointer}
.p-pin-reset{background:transparent!important;border:none!important}
.p-pin{width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;border:2px solid #fff;box-shadow:0 2px 8px rgba(15,23,42,.35);font-weight:800;font-size:12px;position:relative}
.p-pin.t-terminal{background:#0b5d7a}.p-pin.t-transit{background:#1d4ed8}.p-pin.t-shift{background:#d97706}
.p-pin-tag{position:absolute;top:29px;left:50%;transform:translateX(-50%);white-space:nowrap;background:rgba(15,23,42,.88);color:#fff;font-size:10px;font-weight:700;padding:1px 6px;border-radius:4px;pointer-events:none}
.faq-item{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px 16px;margin:10px 0}
.faq-item h3{margin-top:0}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;background:#f1f5f9;padding:2px 6px;border-radius:4px}
footer{max-width:1080px;margin:0 auto;padding:24px 20px;border-top:1px solid var(--line);font-size:13px;color:var(--muted)}
footer a{color:var(--accent);text-decoration:none}
.chart-fig{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px;margin:16px 0}.chart-fig img{width:100%;height:auto;display:block;border-radius:6px}.chart-fig figcaption{font-size:12.5px;color:var(--muted);margin-top:8px;line-height:1.5}.finding-card{background:var(--card);border:1px solid var(--line);border-left:4px solid #0b5d7a;border-radius:9px;padding:14px 16px;margin:12px 0}.embed-pre{background:#0f172a;color:#e2e8f0;padding:12px 14px;border-radius:8px;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;overflow-x:auto;white-space:pre-wrap}.copy-btn{border:1px solid var(--accent);background:#fff;color:var(--accent);padding:6px 12px;border-radius:7px;font-size:12.5px;font-weight:700;cursor:pointer}.copy-btn:hover{background:var(--accent);color:#fff}.alert-box{background:#f0fdfa;border:1px solid #99f6e4;border-left:4px solid #0f766e;border-radius:10px;padding:15px 17px;margin:20px 0}.alert-form{display:grid;grid-template-columns:2fr 1.2fr 1.2fr auto;gap:9px;align-items:end;margin-top:10px}.alert-form label{display:block;font-size:11.5px;font-weight:700;color:var(--muted);margin-bottom:3px}.alert-form input,.alert-form select{width:100%;padding:8px 10px;border:1px solid #cbd5e1;border-radius:7px;font-size:13.5px;background:#fff;color:var(--ink)}.alert-msg{margin-top:8px;font-size:12.5px;font-weight:700;color:#0f766e}.dossier-card.featured{border:2px solid #0b5d7a;box-shadow:0 4px 16px rgba(11,93,122,.10)}.diff-strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin:10px 0;font-size:12.5px}.diff-pill{background:#fff;border:1px solid #fde68a;border-radius:7px;padding:7px 9px;color:#0f172a}@media (max-width:760px){.alert-form{grid-template-columns:1fr}}@media (max-width:720px){table{display:block;overflow-x:auto}}
""".strip()


def esc(v) -> str:
    return html.escape(str(v), quote=True)


def rel_url(base_path: str, *segs: str, trailing_slash: bool = True) -> str:
    clean = [s.strip("/") for s in segs if s and s.strip("/")]
    prefix = base_path.rstrip("/")
    path = prefix + ("/" + "/".join(clean) if clean else "")
    if not path:
        return "/"
    return f"{path}/" if trailing_slash else path


def abs_url(domain: str, base_path: str, *segs: str, trailing_slash: bool = True) -> str:
    return domain.rstrip("/") + rel_url(base_path, *segs, trailing_slash=trailing_slash)


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def shingles(tokens: list[str], n: int = 3) -> set[tuple[str, ...]]:
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)} if len(tokens) >= n else set()


def jaccard(a: set, b: set) -> float:
    return (len(a & b) / len(a | b)) if (a and b) else 0.0


def extract_port_text(port: dict) -> str:
    parts = [
        port.get("quick_answer", ""),
        port.get("terminal_layout", ""),
        port.get("parking_audit", ""),
        port.get("shuttle_and_rideshare", ""),
        port.get("luggage_and_debarkation_tips", ""),
    ]
    for faq in port.get("faqs", []):
        parts.extend([faq.get("q", ""), faq.get("a", "")])
    return " ".join(parts)


def evaluate_ports_quality(ports: list[dict]) -> dict:
    report = {}
    shingle_map = {}
    warnings = []

    for p in ports:
        slug = p["slug"]
        reasons = []
        for f in REQUIRED_PORT_FIELDS:
            if p.get(f) is None or p.get(f) == "":
                reasons.append(f"missing_field:{f}")
        if not HTTPS_URL_RE.match(str(p.get("official_source_url", ""))):
            reasons.append("invalid_or_missing_https_official_source_url")
        if not DATE_RE.match(str(p.get("verified_date", ""))):
            reasons.append("invalid_or_missing_verified_date")
        if len(str(p.get("seo_title", ""))) > 62:
            reasons.append(f"seo_title_too_long:{len(p.get('seo_title', ''))}")
        text = extract_port_text(p)
        tokens = tokenize(text)
        if len(tokens) < MIN_UNIQUE_WORDS_PORT:
            reasons.append(f"low_unique_words:{len(tokens)}<{MIN_UNIQUE_WORDS_PORT}")
        shingle_map[slug] = shingles(tokens, 3)
        report[slug] = {"unique_words": len(tokens), "reasons": reasons, "passed": not reasons}

    for a, b in itertools.combinations(shingle_map.keys(), 2):
        sim = jaccard(shingle_map[a], shingle_map[b])
        if sim > MAX_JACCARD_SIMILARITY:
            msg = f"port_similarity_high:{a}<->{b}={sim:.3f}"
            warnings.append(msg)
            for k in (a, b):
                report[k]["reasons"].append(msg)
                report[k]["passed"] = False

    return {"ports": report, "pairwise_warnings": warnings}


INTERNAL_JARGON_PATTERNS = [
    re.compile(r"Editorial Firewall F[1-4]", re.IGNORECASE),
    re.compile(r"\bP[2-5]\s*[x×]\s*F[1-4]\b", re.IGNORECASE),
    re.compile(r"\bP4\s+(?:WAV|Neutral|Accessibility)\b", re.IGNORECASE),
    re.compile(r"\bP5\s+(?:B2B|Travel)\b", re.IGNORECASE),
]


def audit_forbidden_copy(dist_dir: Path) -> list[str]:
    hits = []
    for html_file in dist_dir.rglob("*.html"):
        rel = str(html_file.relative_to(dist_dir))
        text = html_file.read_text(encoding="utf-8", errors="ignore")
        for pat in FORBIDDEN_COPY_PATTERNS:
            if pat.search(text):
                hits.append(f"{rel} matched {pat.pattern}")
        # Allow internal code definitions only inside /methodology/
        if not rel.startswith("methodology"):
            for pat in INTERNAL_JARGON_PATTERNS:
                if pat.search(text):
                    hits.append(f"{rel} leaked internal code: {pat.pattern}")
    return hits


def audit_dataset_jsonld(dist_dir: Path) -> list[str]:
    """Enforce Google Search Console Dataset structured-data requirements (creator, license, name, description, isAccessibleForFree)."""
    violations = []
    ld_pat = re.compile(r'<script\s+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)
    for html_file in sorted(dist_dir.rglob("*.html")):
        rel = str(html_file.relative_to(dist_dir))
        text = html_file.read_text(encoding="utf-8", errors="ignore")
        for m in ld_pat.finditer(text):
            try:
                obj = json.loads(m.group(1))
            except json.JSONDecodeError as exc:
                violations.append(f"{rel}: invalid JSON-LD ({exc})")
                continue
            nodes = obj.get("@graph", [obj]) if isinstance(obj, dict) else []
            for node in nodes:
                if isinstance(node, dict) and node.get("@type") == "Dataset":
                    for req_key in ("name", "description", "url", "creator", "license"):
                        if not node.get(req_key):
                            violations.append(f"{rel}: Dataset missing required/recommended field '{req_key}'")
                    creator = node.get("creator")
                    if isinstance(creator, dict) and not creator.get("name"):
                        violations.append(f"{rel}: Dataset creator missing 'name'")
                    if node.get("isAccessibleForFree") is None:
                        violations.append(f"{rel}: Dataset missing 'isAccessibleForFree'")
    return violations


PREVIEW_LEAK_PATTERNS = [
    re.compile(r"Payhip PDF Export Ready", re.IGNORECASE),
    re.compile(r"window\.print\s*\(", re.IGNORECASE),
    re.compile(r"Print / Save PDF", re.IGNORECASE),
]


def audit_preview_leak(dist_dir: Path) -> list[str]:
    """Prevent paid PDF full text or print-to-PDF giveaway banners from leaking onto public preview pages."""
    leaks = []
    dossiers_dir = dist_dir / "dossiers"
    if not dossiers_dir.exists():
        return leaks
    for f in sorted(dossiers_dir.glob("*-dossier-*.html")):
        txt = f.read_text(encoding="utf-8", errors="ignore")
        rel = str(f.relative_to(dist_dir))
        for pat in PREVIEW_LEAK_PATTERNS:
            if pat.search(txt):
                leaks.append(f"{rel}: matched forbidden giveaway pattern {pat.pattern}")
        if '<meta name="robots" content="noindex, follow">' not in txt:
            leaks.append(f"{rel}: missing noindex, follow")
        if '<link rel="canonical"' not in txt:
            leaks.append(f"{rel}: missing canonical to parent /ports/ page")
    return leaks


INVISIBLE_URL_CHARS = ("\u2060", "\u200b", "\u200c", "\u200d", "\ufeff", "\u00ad")


def audit_outbound_and_internal_links(dist_dir: Path) -> list[str]:
    """Scan all generated HTML & JSON for broken internal links, invisible Unicode
    characters (e.g. U+2060 / %E2%81%A0), or stray trailing punctuation in outbound URLs."""
    violations = []
    valid_paths = set()
    for p in dist_dir.rglob("*"):
        if p.is_file():
            rel_p = "/" + p.relative_to(dist_dir).as_posix()
            valid_paths.add(rel_p)
            if p.name == "index.html":
                d_rel = "/" + p.parent.relative_to(dist_dir).as_posix()
                valid_paths.add("/" if d_rel == "/." else d_rel + "/")

    href_pat = re.compile(r'href\s*=\s*["\']([^"\']+)["\']', re.I)
    for hf in sorted(dist_dir.rglob("*.html")):
        rel = str(hf.relative_to(dist_dir))
        txt = hf.read_text(encoding="utf-8", errors="ignore")
        for m in href_pat.finditer(txt):
            href = m.group(1)
            if href.startswith(("mailto:", "tel:", "javascript:", "#")):
                continue
            if any(ch in href for ch in INVISIBLE_URL_CHARS) or "%e2%81%a0" in href.lower() or "%e2%80%8b" in href.lower():
                violations.append(f"{rel}: invisible Unicode char in href '{href}'")
            if href.startswith("http"):
                if href.endswith((".", ",", ";", ")")):
                    violations.append(f"{rel}: stray trailing punctuation in outbound URL '{href}'")
                if re.search(r"\s", href):
                    violations.append(f"{rel}: whitespace in outbound URL '{href}'")
            elif href.startswith("/") and not href.startswith("//"):
                clean = href.split("#")[0].split("?")[0]
                if clean and clean not in valid_paths and not clean.startswith("/api/"):
                    violations.append(f"{rel}: broken internal link '{href}'")
    return violations


def audit_onpage_seo_and_cwv(dist_dir: Path) -> list[str]:
    """Enforce 2026 US mainstream SEO & Core Web Vitals checks across all indexable HTML pages:
    title <= 62 chars, meta description <= 160 chars, og:image, favicon, canonical, single H1,
    and explicit width/height on every <img> tag to prevent CLS."""
    violations = []
    img_pat = re.compile(r"<img\b[^>]*>", re.I)
    for hf in sorted(dist_dir.rglob("*.html")):
        rel = str(hf.relative_to(dist_dir))
        txt = hf.read_text(encoding="utf-8", errors="ignore")
        # Strip inline <script> blocks so JS template strings don't trigger HTML checks
        html_only = re.sub(r"<script\b[^>]*>.*?</script>", "", txt, flags=re.S | re.I)
        m_rob = re.search(r'<meta\s+name="robots"\s+content="([^"]*)"', html_only, re.I)
        is_noindex = bool(m_rob and "noindex" in m_rob.group(1).lower())

        for im_tag in img_pat.findall(html_only):
            if "width=" not in im_tag.lower() or "height=" not in im_tag.lower():
                violations.append(f"{rel}: <img> missing explicit width/height (CLS risk): {im_tag[:80]}")

        if is_noindex:
            continue

        m_title = re.search(r"<title>(.*?)</title>", html_only, re.S | re.I)
        title_txt = html.unescape(m_title.group(1).strip()) if m_title else ""
        if not title_txt or len(title_txt) > 62:
            violations.append(f"{rel}: title length {len(title_txt)} > 62 ('{title_txt}')")

        m_desc = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', html_only, re.I)
        desc_txt = html.unescape(m_desc.group(1).strip()) if m_desc else ""
        if not desc_txt or len(desc_txt) > 160:
            violations.append(f"{rel}: meta description length {len(desc_txt)} > 160")

        if 'property="og:image"' not in html_only:
            violations.append(f"{rel}: missing og:image")
        if 'rel="icon"' not in html_only:
            violations.append(f"{rel}: missing favicon link")
        if 'rel="canonical"' not in html_only:
            violations.append(f"{rel}: missing canonical link")

        h1_count = len(re.findall(r"<h1\b", html_only, re.I))
        if h1_count != 1:
            violations.append(f"{rel}: expected exactly 1 <h1>, found {h1_count}")
    return violations


def render_email_alert_box(default_port: str, source_page: str, default_role: str = "cruiser", heading: str = "", subcopy: str = "") -> str:
    """Firewall-compliant 2027 Tariff Change Alert signup wired to POST /api/subscribe (Cloudflare KV)."""
    title = heading or "Free 2027 Cruise Port Tariff & Rule Change Alert"
    sub = subcopy or (
        "Get a short email when any of these 6 US ports hikes garage rates, opens a new terminal "
        "(like Port Canaveral CT6 East), or changes Luggage Valet rules. Quarterly updates only — zero spam."
    )
    ports_opts = [
        ("all_6", "All 6 US Cruise Ports"),
        ("port-canaveral", "Port Canaveral (MCO)"),
        ("portmiami", "PortMiami (MIA)"),
        ("port-everglades", "Port Everglades (FLL)"),
        ("seattle-pier-91", "Seattle Pier 91/66 (SEA)"),
        ("port-of-galveston", "Galveston (HOU/IAH)"),
        ("long-beach-los-angeles", "Long Beach / San Pedro (LA)"),
    ]
    p_html = "".join(
        f'<option value="{esc(v)}"{" selected" if v == default_port else ""}>{esc(lbl)}</option>'
        for v, lbl in ports_opts
    )
    r_cruiser = " selected" if default_role != "travel_advisor" else ""
    r_adv = " selected" if default_role == "travel_advisor" else ""
    btn_txt = "Request Advisor Alerts" if default_role == "travel_advisor" else "Get Free 2027 Alerts"
    return f"""
<section class="alert-box" aria-label="{esc(title)}">
  <div><span class="badge tier-a">Free Email Alert · Quarterly &amp; Tariff Hikes Only</span></div>
  <h3 style="margin:5px 0 3px">{esc(title)}</h3>
  <p style="margin:0;font-size:13px;color:var(--muted)">{esc(sub)}</p>
  <form class="alert-form" data-alert-form="1" data-source-page="{esc(source_page)}">
    <div>
      <label for="alertEmail">Email Address</label>
      <input id="alertEmail" name="email" type="email" required maxlength="120" placeholder="you@example.com">
    </div>
    <div>
      <label for="alertPort">Port Watch</label>
      <select id="alertPort" name="port_interest">{p_html}</select>
    </div>
    <div>
      <label for="alertRole">I Am A...</label>
      <select id="alertRole" name="role">
        <option value="cruiser"{r_cruiser}>Cruiser / Family</option>
        <option value="travel_advisor"{r_adv}>Travel Advisor (B2B)</option>
      </select>
    </div>
    <div>
      <button class="cta" type="submit" style="margin:0;border:none;cursor:pointer;white-space:nowrap">{esc(btn_txt)}</button>
    </div>
  </form>
  <div class="alert-msg" data-alert-msg="1" role="status"></div>
</section>
<script>
(function(){{
  "use strict";
  var form = document.querySelector('form[data-alert-form="1"]');
  if(!form || form.dataset.bound) return;
  form.dataset.bound = "1";
  var msgEl = form.parentNode.querySelector('[data-alert-msg="1"]');
  form.addEventListener("submit", function(e){{
    e.preventDefault();
    var fd = new FormData(form);
    var payload = {{
      email: String(fd.get("email") || "").trim(),
      port_interest: String(fd.get("port_interest") || "all_6"),
      role: String(fd.get("role") || "cruiser"),
      source_page: form.getAttribute("data-source-page") || window.location.pathname
    }};
    msgEl.style.color = "#0b5d7a";
    msgEl.textContent = "Saving your 2027 alert subscription...";
    if(window.location.protocol !== "http:" && window.location.protocol !== "https:"){{
      msgEl.textContent = "Saved in preview mode (connects to /api/subscribe on cruise.webmaster-kazu.com).";
      return;
    }}
    fetch("/api/subscribe", {{
      method: "POST",
      headers: {{"Content-Type": "application/json"}},
      body: JSON.stringify(payload)
    }})
      .then(function(r){{ return r.json().then(function(j){{ return {{ok: r.ok, status: r.status, body: j}}; }}); }})
      .then(function(res){{
        if(res.ok && res.body){{
          msgEl.style.color = "#166534";
          msgEl.textContent = res.body.message || "Subscribed to 2027 Tariff Alerts!";
          form.reset();
        }} else {{
          msgEl.style.color = "#991b1b";
          msgEl.textContent = (res.body && res.body.error) || "Could not save right now. Please try again.";
        }}
      }})
      .catch(function(){{
        msgEl.style.color = "#991b1b";
        msgEl.textContent = "Network error — please try again in a moment.";
      }});
  }});
}})();
</script>
"""


def status_badge(status: str) -> str:
    m = {
        "official": ("tier-a", "Official Confirmed"),
        "rider": ("tier-b", "Cruiser Reported"),
        "unverified": ("tier-d", "Tier D: Unverified"),
    }
    cls, lbl = m.get(status, ("tier-c", "Estimate"))
    return f'<span class="badge {cls}">{lbl}</span>'


def enrich_entity_graph(site: dict, json_ld: dict) -> dict:
    """Attach canonical Organization, WebSite & Person @id entities to every page's JSON-LD @graph
    for Google Knowledge Graph / E-E-A-T entity disambiguation."""
    domain = site["domain"].rstrip("/")
    org_id = f"{domain}/#organization"
    web_id = f"{domain}/#website"
    author_id = f"{domain}/#author"
    same_as = site.get("author_same_as", [
        "https://webmaster-kazu.com/",
        "https://robotaxi.webmaster-kazu.com/",
    ])
    org_node = {
        "@type": "Organization",
        "@id": org_id,
        "name": site["name"],
        "url": f"{domain}/",
        "logo": {
            "@type": "ImageObject",
            "url": site.get("logo_url", f"{domain}/favicon-48.png"),
            "width": 48,
            "height": 48,
        },
        "sameAs": same_as,
    }
    website_node = {
        "@type": "WebSite",
        "@id": web_id,
        "name": site["name"],
        "alternateName": "cruise.webmaster-kazu.com",
        "url": f"{domain}/",
        "publisher": {"@id": org_id},
    }
    author_node = {
        "@type": "Person",
        "@id": author_id,
        "name": "Kazutaka Kobayashi",
        "alternateName": "webmaster-kazu",
        "url": "https://webmaster-kazu.com/",
        "sameAs": same_as,
    }

    if "@graph" in json_ld and isinstance(json_ld["@graph"], list):
        nodes = list(json_ld["@graph"])
    else:
        single = {k: v for k, v in json_ld.items() if k != "@context"}
        nodes = [single]

    # Link Article / Dataset / WebPage nodes to canonical @id entities & ensure Article has image
    default_img = site.get("default_og_image", f"{domain}/og-port-exit-atlas-2027.png")
    for n in nodes:
        if not isinstance(n, dict):
            continue
        t = n.get("@type")
        if t in ("Article", "WebPage", "CollectionPage", "AboutPage"):
            n.setdefault("isPartOf", {"@id": web_id})
        if t == "Article":
            n["author"] = {"@id": author_id}
            n["publisher"] = {"@id": org_id}
            n.setdefault("image", default_img)
        if t == "Dataset":
            n["creator"] = {"@type": "Organization", "@id": org_id, "name": site["name"], "url": f"{domain}/"}

    existing_ids = {n.get("@id") for n in nodes if isinstance(n, dict)}
    prefix = []
    if org_id not in existing_ids:
        prefix.append(org_node)
    if web_id not in existing_ids:
        prefix.append(website_node)
    if author_id not in existing_ids:
        prefix.append(author_node)

    return {"@context": "https://schema.org", "@graph": prefix + nodes}


def render_shell(
    *,
    site: dict,
    base_path: str,
    title: str,
    desc: str,
    canonical: str,
    robots: str,
    json_ld: dict,
    body: str,
    og_image: str = "",
    og_image_w: int = 1200,
    og_image_h: int = 630,
) -> str:
    domain = site["domain"].rstrip("/")
    img_url = og_image or site.get("default_og_image", f"{domain}/og-port-exit-atlas-2027.png")
    enriched_ld = enrich_entity_graph(site, json_ld)
    ld_str = json.dumps(enriched_ld, ensure_ascii=False, separators=(",", ":"))
    return f"""<!DOCTYPE html>
<html lang="en-US">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{esc(robots)}">
<meta name="theme-color" content="#0b2538">
<link rel="canonical" href="{esc(canonical)}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-48.png" sizes="48x48" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:locale" content="en_US">
<meta property="og:site_name" content="{esc(site['name'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(img_url)}">
<meta property="og:image:width" content="{og_image_w}">
<meta property="og:image:height" content="{og_image_h}">
<meta property="og:image:alt" content="{esc(title)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(img_url)}">
<style>{CRITICAL_CSS}</style>
<script type="application/ld+json">{ld_str}</script>
</head>
<body>
<a class="skip-link" href="#main-content">Skip to main content</a>
<header>
  <nav aria-label="Primary">
    <a class="brand" href="{esc(rel_url(base_path))}">{esc(site['name'])}</a>
    <div class="links">
      <a href="{esc(rel_url(base_path))}">Calculator</a>
      <a href="{esc(rel_url(base_path, 'ports'))}">6 Ports</a>
      <a href="{esc(rel_url(base_path, 'changes', '2027'))}">2027 Changes</a>
      <a href="{esc(rel_url(base_path, 'conflicts'))}">Source Conflicts</a>
      <a href="{esc(rel_url(base_path, 'luggage-valet'))}">Luggage Valet</a>
      <a href="{esc(rel_url(base_path, 'accessibility'))}">Accessibility</a>
      <a href="{esc(rel_url(base_path, 'for-travel-agents'))}">Travel Advisors</a>
      <a href="{esc(rel_url(base_path, 'research'))}">Data Studies</a>
      <a href="{esc(rel_url(base_path, 'dossiers'))}">PDF Dossiers</a>
      <a href="{esc(rel_url(base_path, 'methodology'))}">Methodology</a>
    </div>
  </nav>
</header>
<main id="main-content">
{body}
</main>
<footer>
  <p><strong>Independent &amp; Reader-Funded:</strong> {esc(site['methodology_note'])} <a href="{esc(rel_url(base_path, 'methodology'))}">Read Methodology &amp; Editorial Standards &rarr;</a></p>
  <p>Audited <time datetime="{esc(site['updated_date'])}">{esc(site['updated_date'])}</time> &middot; Next review: {esc(site.get('next_review_date', '2027-03-16'))} &middot; <a href="{esc(rel_url(base_path, 'data-export'))}">Open Data (CDS 1.1)</a> &middot; Sister audit: <a href="{esc(site['sister_site_url'])}" target="_blank" rel="noopener noreferrer">{esc(site['sister_site_name'])} &nearr;</a> &middot; <a href="{esc(rel_url(base_path, 'about'))}">About</a> &middot; <a href="{esc(rel_url(base_path, 'sitemap.xml', trailing_slash=False))}">Sitemap</a> &middot; <a href="/llms.txt">llms.txt</a></p>
</footer>
</body>
</html>
"""

def render_port_map_embed(port: dict) -> str:
    mc = port["map_config"]
    safe_json = json.dumps(mc, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"""
<section class="port-map-sec" aria-label="Interactive {esc(port['name'])} Terminal &amp; Transit Map">
  <div class="port-map-head">
    <h2>Interactive {esc(port['name'])} Terminal, Garage &amp; Airport Corridor Map</h2>
    <a class="cta" style="margin:0;padding:7px 12px;font-size:13px" href="/#{esc(port['slug'])}">Open Same-Day Flight &amp; 8-Day Parking Calculator &rarr;</a>
  </div>
  <div class="port-map-wrap" id="portMapWrap">
    <div class="port-map-tools">
      <button id="pmTileBtn" type="button">Esri Map</button>
      <button id="pmResetBtn" type="button">Recenter</button>
    </div>
    <div id="portMap" aria-label="{esc(port['name'])} Terminal Map"></div>
  </div>
</section>
<script>
(function(){{
  "use strict";
  var cfg = {safe_json};
  var map = null, tile = null, tileMode = "osm", loaded = false;
  var glyphs = {{terminal:"&#9875;",transit:"&#9992;",shift:"!"}};
  function esc(s){{return String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");}}
  function attachTiles(){{
    if(!map||!window.L) return;
    if(tile) map.removeLayer(tile);
    var u = tileMode==="osm"
      ? "https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png"
      : "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}";
    var a = tileMode==="osm" ? "&copy; OpenStreetMap contributors" : "Tiles &copy; Esri";
    tile = L.tileLayer(u,{{maxZoom:19,attribution:a,alt:"Cruise terminal map tile"}}).addTo(map);
  }}
  function initMap(){{
    if(map||!window.L) return;
    map = L.map("portMap",{{scrollWheelZoom:false}}).setView(cfg.center, cfg.zoom||13);
    attachTiles();
    (cfg.markers||[]).forEach(function(mk, i){{
      var icon = L.divIcon({{
        className:"p-pin-reset",
        html:'<div class="p-pin t-'+esc(mk.type||"terminal")+'">'+(glyphs[mk.type]||"&#9875;")+'<span class="p-pin-tag">'+esc(mk.label)+'</span></div>',
        iconSize:[28,28], iconAnchor:[14,14], popupAnchor:[0,-16]
      }});
      var pop = '<strong>'+esc(mk.label)+'</strong><div style="margin:4px 0">'+esc(mk.desc)+'</div>'
        + (mk.walk_note ? '<div style="font-size:12px;font-weight:700;color:#0b5d7a">'+esc(mk.walk_note)+'</div>' : '');
      var m = L.marker([mk.lat, mk.lng],{{icon:icon}}).bindPopup(pop).addTo(map);
      if(i===0) m.openPopup();
    }});
    document.getElementById("pmTileBtn").addEventListener("click", function(e){{
      tileMode = tileMode==="osm" ? "esri" : "osm";
      e.target.textContent = tileMode==="osm" ? "Esri Map" : "OSM Map";
      attachTiles();
    }});
    document.getElementById("pmResetBtn").addEventListener("click", function(){{
      map.setView(cfg.center, cfg.zoom||13, {{animate:true}});
    }});
    setTimeout(function(){{ if(map) map.invalidateSize(); }}, 200);
  }}
  function loadLeaflet(){{
    if(window.L){{ initMap(); return; }}
    if(loaded) return;
    loaded = true;
    var css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css";
    document.head.appendChild(css);
    var js = document.createElement("script");
    js.src = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js";
    js.onload = initMap;
    document.head.appendChild(js);
  }}
  var wrap = document.getElementById("portMapWrap");
  if("IntersectionObserver" in window && wrap){{
    var obs = new IntersectionObserver(function(es){{
      if(es[0].isIntersecting){{ obs.disconnect(); loadLeaflet(); }}
    }}, {{rootMargin:"180px"}});
    obs.observe(wrap);
  }} else {{
    loadLeaflet();
  }}
}})();
</script>
"""


def render_ports_hub(site: dict, base_path: str, ports: list[dict], report: dict, tariff_log: list[dict] | None = None) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "ports")
    title = f"6 US Cruise Ports Compared (2027): Parking, Valet & Airports"
    desc = "Compare 2027 8-day garage billing, airport drive times & Luggage Valet across Port Canaveral, Port Everglades, PortMiami, Seattle, Galveston & LA."

    rows = []
    cards = []
    for p in ports:
        if not report["ports"][p["slug"]]["passed"]:
            continue
        href = rel_url(base_path, "ports", p["slug"])
        valet_fit = p["suitability"]["luggage_valet"]["fit"]
        v_cls = "tier-a" if "FREE" in valet_fit else ("tier-b" if "Paid" in valet_fit else "tier-d")
        eight_day = p["parking_daily_usd"] * 8
        rows.append(
            f"<tr>"
            f"<td><strong><a href=\"{esc(href)}\">{esc(p['name'])}, {esc(p['state'])}</a></strong></td>"
            f"<td>{esc(p['airport_code'])} ({esc(p['airport_distance_mi'])} mi · {esc(p['airport_drive_min'])})</td>"
            f"<td><strong>${esc(p['parking_daily_usd'])}/day</strong><br><small>7nt=8d: ~${eight_day}</small></td>"
            f"<td><span class=\"badge {v_cls}\">{esc(valet_fit)}</span></td>"
            f"<td><time datetime=\"{esc(p['verified_date'])}\">{esc(p['verified_date'])}</time></td>"
            f"</tr>"
        )
        cards.append(
            f'<article class="card">'
            f'<span class="badge tier-a">Audited {esc(p["verified_date"])}</span>'
            f'<span class="badge {v_cls}">Valet: {esc(valet_fit)}</span>'
            f'<h3><a href="{esc(href)}">{esc(p["name"])}, {esc(p["state"])}</a></h3>'
            f'<p>{esc(p["quick_answer"])}</p>'
            f'</article>'
        )

    tariff_section = ""
    if tariff_log:
        trows = "\n".join(
            f"<tr><td><strong>{esc(t['effective_date'])}</strong></td>"
            f"<td><a href=\"{esc(rel_url(base_path, 'ports', t['slug']))}\">{esc(t['port'])}</a></td>"
            f"<td><span class=\"badge tier-{esc(t['tier'].lower())}\">{esc(t['tier_label'])}</span></td>"
            f"<td>{esc(t['change'])}</td></tr>"
            for t in tariff_log
        )
        tariff_section = f"""
<h2>US Cruise Port Parking Tariff Change Log (2025–2027)</h2>
<p>Verified timeline of official port garage rate hikes and terminal parking expansions so cruisers can spot outdated blog prices instantly:</p>
<table>
  <thead><tr><th>Effective Date</th><th>Cruise Port</th><th>Verification</th><th>Tariff / Garage Change</th></tr></thead>
  <tbody>{trows}</tbody>
</table>
"""

    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; 6 US Cruise Ports</div>
<h1>6 US Cruise Ports Compared for 2027: Parking, Valet &amp; Airport Times</h1>
<div class="meta">Audited <time datetime="{esc(site['updated_date'])}">{esc(site['updated_date'])}</time> &middot; Next review: {esc(site.get('next_review_date', '2027-03-16'))} &middot; Arrival + departure day parking math (7 nights = 8 billable days)</div>

<table>
  <thead>
    <tr><th>Cruise Port</th><th>Nearest Airport &amp; Drive</th><th>Official Parking (7nt=8d)</th><th>Luggage Valet</th><th>Audited</th></tr>
  </thead>
  <tbody>{''.join(rows)}</tbody>
</table>
<p><small>Planning a 2027 sailing? Check our <a href="{esc(rel_url(base_path, 'changes', '2027'))}" style="color:var(--accent);font-weight:700">2027 Cruise Port Changes Tracker &rarr;</a> and <a href="{esc(rel_url(base_path, 'conflicts'))}" style="color:var(--accent);font-weight:700">Source Conflict Ledger &rarr;</a>.</small></p>

{tariff_section}

<h2>Detailed Port-by-Port Audits (One Permanent URL per Port)</h2>
<div class="grid">{''.join(cards)}</div>
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "name": title, "url": url, "dateModified": site["updated_date"]},
            {
                "@type": "Dataset",
                "name": "US Cruise Port Disembarkation, 8-Day Parking & Luggage Valet Audit (2027 Season)",
                "description": desc,
                "url": url,
                "dateModified": site["updated_date"],
                "temporalCoverage": "2025/2027",
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "creator": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
                "isAccessibleForFree": True,
                "distribution": [
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": abs_url(domain, base_path, "data", "curb-audit-cds-v1.csv", trailing_slash=False)},
                    {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": abs_url(domain, base_path, "data", "curb-audit-cds-v1.json", trailing_slash=False)}
                ],
                "variableMeasured": ["Airport Distance", "8-Day Parking Cost", "Luggage Valet Status", "Disembarkation Timing"]
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "6 US Cruise Ports", "item": url},
                ]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=title, desc=desc, canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)

def render_port_page(site: dict, base_path: str, port: dict, scenarios: list[dict], products_by_id: dict, other_ports: list[dict], passed: bool) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "ports", port["slug"])
    title = port["seo_title"]
    desc = port["meta_description"]

    qc = port["quick_check"]
    timeline_rows = "\n".join(
        f"<tr><td><strong>{esc(t['stage'])}</strong></td><td>{esc(t['event'])}</td><td>{esc(t['note'])}</td></tr>"
        for t in port["timeline_steps"]
    )
    opt_rows = "\n".join(
        f"<tr>"
        f"<td><strong>{esc(o['option'])}</strong></td>"
        f"<td><span class=\"badge tier-{esc(o['tier'].lower())}\">{esc(o['tier_label'])}</span></td>"
        f"<td><strong>{esc(o['cost_range'])}</strong></td>"
        f"<td>{esc(o['wait_est'])}</td>"
        f"<td>{esc(o['best_for'])}</td>"
        f"</tr>"
        for o in port["transport_options"]
    )
    suit_rows = "\n".join(
        f"<tr>"
        f"<td><strong>{esc(sc['label'])}</strong><br><small>{esc(sc['question'])}</small></td>"
        f"<td>{status_badge(port['suitability'][sc['id']]['status'])} <strong>{esc(port['suitability'][sc['id']]['fit'])}</strong></td>"
        f"<td>{esc(port['suitability'][sc['id']]['note'])}</td>"
        f"</tr>"
        for sc in scenarios
    )
    sc_rows = "\n".join(
        f"<tr>"
        f"<td><strong>{esc(r['item'])}</strong></td>"
        f"<td>{esc(r['app_web'])}</td>"
        f"<td>{esc(r['port_auth'])}</td>"
        f"<td>{esc(r['onboard_rider'])}</td>"
        f"<td>{status_badge(r['status'])}</td>"
        f"</tr>"
        for r in port.get("source_check", [])
    )
    source_check_html = (
        f'<h2 id="source-check">Source-by-Source Check: Cruise App vs. Port Authority vs. Onboard</h2>'
        f'<p>When booking websites, port authorities, and rider reports show different details, compare each source neutrally below. <strong>Final authority is always the ship\'s gangway sign and onboard daily program.</strong></p>'
        f'<table><thead><tr><th>Detail</th><th>Cruise App / Website</th><th>Port Authority</th><th>Onboard / Cruiser Reality</th><th>Status</th></tr></thead>'
        f'<tbody>{sc_rows}</tbody></table>'
        f'<p><small>See more cross-port discrepancies in our <a href="{esc(rel_url(base_path, "conflicts"))}" style="color:var(--accent);font-weight:700">Cruise Port Source Conflict Ledger &rarr;</a>.</small></p>'
        if sc_rows else ""
    )

    one_way_html = ""
    if port.get("one_way_note"):
        one_way_html = (
            f'<section id="one-way" class="card" style="margin:16px 0;border-left:4px solid #1d4ed8;background:#eff6ff">'
            f'<span class="badge tier-b">One-Way / Repositioning Cruises (2027)</span>'
            f'<h3 style="margin:4px 0">Ending or Starting a One-Way Cruise at {esc(port["name"])}?</h3>'
            f'<p style="margin:0;font-size:13.5px">{esc(port["one_way_note"])}</p>'
            f'</section>'
        )

    what_changed_html = ""
    if port.get("what_changed_2027"):
        what_changed_html = (
            f'<section class="card" style="margin:14px 0;border-left:4px solid #0b5d7a;background:#f8fafc">'
            f'<span class="badge tier-a">What Changed for 2027</span>'
            f'<span class="badge tier-b">Checked {esc(port["verified_date"])} &middot; Next review: {esc(site.get("next_review_date", "2027-03-16"))}</span>'
            f'<p style="margin:6px 0 0;font-size:13.5px">{esc(port["what_changed_2027"])}</p>'
            f'</section>'
        )

    bundle_prod = products_by_id["us-6port-bundle"]
    dossier = products_by_id.get(port.get("dossier_ref", ""), bundle_prod)
    single_port_btn = (
        f'<a class="cta-sec" style="margin:0" href="{esc(dossier["payhip_url"])}" target="_blank" rel="sponsored noopener noreferrer">Single Port Only: {esc(port["name"])} ({esc(dossier["price"])}) &nearr;</a>'
        if dossier["id"] != "us-6port-bundle" else ""
    )
    port_alert_html = render_email_alert_box(port["slug"], f"/ports/{port['slug']}/")
    bench_html = ""
    bc = port.get("benchmark_callout")
    if isinstance(bc, dict):
        bench_html = (
            f'<section class="card" style="margin:16px 0;border-left:4px solid #0b2538;background:#f8fafc" aria-label="2027 Open-Data Benchmark Context">'
            f'<span class="badge tier-a">2027 Benchmark Snapshot · {esc(port["name"])}</span>'
            f'<p style="margin:6px 0 4px;font-size:13.5px"><strong>{esc(bc["stat_line"])}</strong></p>'
            f'<p style="margin:0 0 8px;font-size:13px;color:var(--muted)">{esc(bc["short_note"])}</p>'
            f'<div style="display:flex;flex-wrap:wrap;gap:12px;font-size:13px">'
            f'<a href="{esc(rel_url(base_path, "research", "parking-vs-airport-cost-per-mile-2027"))}">8-Day Parking vs. Airport $/Mile Study &rarr;</a>'
            f'<a href="{esc(rel_url(base_path, "research", "us-cruise-port-benchmark-2026"))}">Seasonal Terminal Congestion Benchmark &rarr;</a>'
            f'</div></section>'
        )
    sister_html = ""
    sr = port.get("sister_robotaxi_link")
    if isinstance(sr, dict):
        sister_html = (
            f'<div class="card" style="margin-top:16px;border-left:4px solid #0f766e;background:#f0fdfa">'
            f'<span class="badge tier-b">Sister Mobility Audit · robotaxi.webmaster-kazu.com</span>'
            f'<h3 style="margin:4px 0">{esc(sr["label"])}</h3>'
            f'<p style="margin:0 0 8px;font-size:13.5px">{esc(sr["note"])}</p>'
            f'<a class="cta" style="margin:0;background:#0f766e" href="{esc(sr["url"])}" target="_blank" rel="noopener noreferrer">Open Autonomous Ride Audit &nearr;</a>'
            f'</div>'
        )
    faq_html = "\n".join(
        f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>'
        for f in port["faqs"]
    )
    other_links = "".join(
        f'<li><a href="{esc(rel_url(base_path, "ports", op["slug"]))}">{esc(op["name"])}, {esc(op["state"])}</a> ({esc(op["airport_code"])} · ${esc(op["parking_daily_usd"])}/day)</li>'
        for op in other_ports
    )

    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; <a href="{esc(rel_url(base_path, 'ports'))}">6 Cruise Ports</a> &rsaquo; {esc(port['name'])}, {esc(port['state'])}</div>
<h1>{esc(port['h1'])}</h1>
<div class="meta">
  <span class="badge tier-a">Audited {esc(port['verified_date'])}</span>
  <span class="badge tier-b">Next review: {esc(site.get('next_review_date', '2027-03-16'))}</span>
  Primary Airport: <strong>{esc(port['airport_name'])}</strong> ({esc(port['airport_distance_mi'])} mi · {esc(port['airport_drive_min'])})
</div>

<div class="answer-box"><strong>Quick Disembarkation Verdict</strong>{esc(port['quick_answer'])}</div>
{what_changed_html}

<section class="quick-check" aria-label="At-a-Glance Port Summary">
  <div class="qc-item"><strong>1. Same-Day Flight Timing</strong>{esc(qc['same_day_flight'])}</div>
  <div class="qc-item"><strong>2. Parking &amp; 8-Day Math</strong>{esc(qc['parking_billing'])}</div>
  <div class="qc-item"><strong>3. Luggage Valet Status</strong>{esc(qc['luggage_valet'])} <a href="{esc(rel_url(base_path, 'luggage-valet'))}" style="color:var(--accent);font-weight:700">6-Port Valet Audit &rarr;</a></div>
  <div class="qc-item"><strong>4. Wheelchair &amp; WAV Access</strong>{esc(qc['ada_wav_note'])} <a href="{esc(rel_url(base_path, 'accessibility'))}" style="color:var(--accent);font-weight:700">Accessibility Audit &rarr;</a></div>
</section>

{render_port_map_embed(port)}

<h2>Parking, Shuttle &amp; Transfer Comparison (Why a 7-Night Cruise Costs 8 Parking Days)</h2>
<table>
  <thead><tr><th>Option</th><th>Provenance Tier</th><th>Cost Range (Observed / Official)</th><th>Wait / Walk Note</th><th>Best For</th></tr></thead>
  <tbody>{opt_rows}</tbody>
</table>
<p><small><strong>Official Port Source ({esc(port['verified_date'])}):</strong> <a href="{esc(port['official_source_url'])}" target="_blank" rel="noopener noreferrer" style="color:var(--accent);font-weight:600">{esc(port['official_source_name'])} &nearr;</a> &middot; <strong>Lost-Ticket Policy:</strong> {esc(port['lost_ticket_max'])}</small></p>

<section class="firewall-box" aria-label="Optional Printable Dossier (Strictly Below Objective Table)">
  <div><span class="badge tier-c">Independent &amp; Reader-Funded · Optional Offline PDF</span></div>
  <h3 style="margin:6px 0 4px">Want the Printable 1-Page Carry-On Checklist for {esc(port['name'])}?</h3>
  <p style="margin:0;font-size:13px;color:#92400e">All verified port facts on this page stay 100% free. The downloadable Payhip PDF adds three offline tools not on the free webpage:</p>
  <div class="diff-strip">
    <div class="diff-pill"><strong>1. Tear-Out 1-Page Checklist:</strong> Carry-on sheet with ship, flight &amp; garage blanks (offline).</div>
    <div class="diff-pill"><strong>2. Fill-In Flight &amp; Group Math:</strong> Back-calculation &amp; 3–8 pax cost-split worksheets.</div>
    <div class="diff-pill"><strong>3. Free v1.x Tariff Refreshes:</strong> Updated PDFs via Payhip if port rates change.</div>
  </div>
  <div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:10px">
    <a class="cta" style="margin:0" href="{esc(bundle_prod['payhip_url'])}" target="_blank" rel="sponsored noopener noreferrer">Best Value: All 6 Ports Bundle ($19) &nearr;</a>
    {single_port_btn}
    <a class="cta-sec" style="margin:0" href="{esc(rel_url(base_path, 'dossiers', port['slug'] + '-dossier-2026-12.html', trailing_slash=False))}">See Teaser Preview</a>
  </div>
</section>

<h2>Disembarkation Morning Timeline: When Can You Reach {esc(port['airport_code'])}?</h2>
<table>
  <thead><tr><th>Window</th><th>Milestone</th><th>Operational Reality</th></tr></thead>
  <tbody>{timeline_rows}</tbody>
</table>

{source_check_html}
{one_way_html}

<h2>Terminal Layout, Garages, Shuttles &amp; Luggage Deep Dive</h2>
<div class="grid">
  <section class="card"><h3>Terminal Layout &amp; GPS Traps</h3><p>{esc(port['terminal_layout'])}</p></section>
  <section class="card"><h3>Official vs. Off-Site Parking Audit</h3><p>{esc(port['parking_audit'])}</p></section>
  <section class="card"><h3>Shuttles, Taxis &amp; Rideshare Reality</h3><p>{esc(port['shuttle_and_rideshare'])}</p></section>
  <section class="card"><h3>Luggage &amp; Debarkation Timing</h3><p>{esc(port['luggage_and_debarkation_tips'])}</p></section>
</div>

<h2>Which Exit Option Fits Your Situation? (6 Scenarios)</h2>
<table>
  <thead><tr><th>Situation</th><th>Verified Status &amp; Fit</th><th>Port-Specific Guidance</th></tr></thead>
  <tbody>{suit_rows}</tbody>
</table>

{bench_html}
{sister_html}

<h2>Frequently Asked Questions: {esc(port['name'])}</h2>
{faq_html}
{port_alert_html}

<div class="card" style="margin-top:20px;background:#f8fafc">
  <strong>Compare Other Audited US Cruise Ports</strong>
  <ul style="margin:8px 0 0">{other_links}</ul>
</div>
"""

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": port["h1"],
                "description": desc,
                "url": url,
                "datePublished": port["verified_date"],
                "dateModified": site["updated_date"],
                "author": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
                "publisher": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "6 Cruise Ports", "item": abs_url(domain, base_path, "ports")},
                    {"@type": "ListItem", "position": 3, "name": port["name"], "item": url},
                ]
            },
            {
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in port["faqs"]]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=title, desc=desc, canonical=url, robots=ROBOTS_INDEX if passed else ROBOTS_NOINDEX, json_ld=json_ld, body=body)

def render_luggage_valet_page(site: dict, base_path: str, lv: dict) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "luggage-valet")
    rows = "\n".join(
        f"<tr>"
        f"<td><strong><a href=\"{esc(rel_url(base_path, 'ports', r['slug']))}\">{esc(r['port'])}</a></strong></td>"
        f"<td><span class=\"badge tier-a\">Official</span><br>{esc(r['official_state'])}</td>"
        f"<td><span class=\"badge tier-b\">Reported</span><br>{esc(r['reported_state'])}</td>"
        f"<td><span class=\"badge tier-d\">Gap / Note</span><br>{esc(r['unverified_gap'])}</td>"
        f"<td><small>{esc(r['cost_cutoff'])}</small></td>"
        f"</tr>"
        for r in lv["comparison_rows"]
    )
    faqs = "\n".join(f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>' for f in lv["faqs"])
    lv_alert_html = render_email_alert_box("all_6", "/luggage-valet/")
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; Luggage Valet Audit</div>
<h1>{esc(lv['h1'])}</h1>
<div class="meta"><span class="badge tier-a">Audited {esc(site['updated_date'])}</span> <span class="badge tier-c">Official / Reported / Unverified Side-by-Side</span></div>
<div class="answer-box"><strong>Bottom Line</strong>{esc(lv['quick_answer'])}</div>
<div class="firewall-box"><strong>Why Phone Answers &amp; FAQs Contradict:</strong> {esc(lv['contradiction_note'])}</div>
<table>
  <thead><tr><th>Cruise Port</th><th>Official Status</th><th>Cruiser-Reported Reality</th><th>Unverified Gap / Conflict</th><th>Fee &amp; Flight Cutoff</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
<h2>Frequently Asked Questions</h2>
{faqs}
{lv_alert_html}
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": lv["page_title"], "url": url, "dateModified": site["updated_date"]},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)}, {"@type": "ListItem", "position": 2, "name": "Luggage Valet Audit", "item": url}]},
            {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in lv["faqs"]]}
        ]
    }
    return render_shell(site=site, base_path=base_path, title=lv["page_title"], desc=lv["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_accessibility_page(site: dict, base_path: str, acc: dict) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "accessibility")
    rows = "\n".join(
        f"<tr>"
        f"<td><strong><a href=\"{esc(rel_url(base_path, 'ports', r['slug']))}\">{esc(r['port'])}</a></strong></td>"
        f"<td><span class=\"badge tier-{esc(r['parking_tier'].lower())}\">Tier {esc(r['parking_tier'])}</span><br>{esc(r['parking_waiver'])}</td>"
        f"<td><span class=\"badge tier-{esc(r['wav_tier'].lower())}\">Tier {esc(r['wav_tier'])}</span><br>{esc(r['wav_status'])}</td>"
        f"<td><small>{esc(r['curb_porter'])}</small></td>"
        f"</tr>"
        for r in acc["port_rows"]
    )
    checks = "".join(f"<li>{esc(x)}</li>" for x in acc["prep_checklist"])
    faqs = "\n".join(f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>' for f in acc["faqs"])
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; Wheelchair &amp; Accessible Transfers</div>
<h1>{esc(acc['h1'])}</h1>
<div class="meta"><span class="badge tier-a">Audited {esc(site['updated_date'])}</span> <span class="badge tier-b">Strictly Neutral · Zero Provider Rankings or Commissions</span></div>
<div class="answer-box"><strong>Key Findings for Wheelchair &amp; Scooter Cruisers</strong>{esc(acc['quick_answer'])}</div>
<div class="firewall-box">{esc(acc['neutrality_notice'])}</div>

<h2>6-Port Disability Parking Waiver &amp; WAV Transfer Matrix</h2>
<table>
  <thead><tr><th>Cruise Port</th><th>Disability Parking Fee-Waiver Rules</th><th>WAV / Accessible Taxi Verification</th><th>Terminal Curb &amp; Porter Notes</th></tr></thead>
  <tbody>{rows}</tbody>
</table>

<h2>60-Day Accessibility Preparation Checklist</h2>
<div class="card"><ol style="margin:4px 0 0;padding-left:20px">{checks}</ol></div>

<div class="card" style="background:#f8fafc;margin-top:16px">
  <strong>Optional Printable Worksheet:</strong> All verification tables above are free. If you prefer a printable offline verification log (with 60-day mobility dimension fields and carrier-confirmation checkboxes), get the <a href="{esc(site.get('payhip_urls', {}).get('accessible-wav-worksheet', rel_url(base_path, 'dossiers')))}" target="_blank" rel="sponsored noopener noreferrer">Accessible Cruise Port &amp; WAV Transfer Worksheet ($12 on Payhip) &nearr;</a> or <a href="{esc(rel_url(base_path, 'dossiers'))}">compare all 4 PDF dossiers &rarr;</a>.
</div>

<h2>Frequently Asked Questions</h2>
{faqs}
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": acc["page_title"], "url": url, "dateModified": site["updated_date"]},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)}, {"@type": "ListItem", "position": 2, "name": "Accessibility & WAV", "item": url}]},
            {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in acc["faqs"]]}
        ]
    }
    return render_shell(site=site, base_path=base_path, title=acc["page_title"], desc=acc["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_travel_agents_page(site: dict, base_path: str, ta: dict) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "for-travel-agents")
    cards = "\n".join(
        f'<section class="card"><span class="badge tier-b">{esc(s["code"])}</span><h3>{esc(s["title"])}</h3><p style="margin:0">{esc(s["desc"])}</p></section>'
        for s in ta["included_sheets"]
    )
    ta_alert_html = render_email_alert_box(
        "all_6", "/for-travel-agents/", default_role="travel_advisor",
        heading="Travel Advisors: Get Quarterly 6-Port Tariff Change Alerts &amp; Agency Updates",
        subcopy="Join our free advisor alert list for quarterly US port parking &amp; Luggage Valet changes, plus $99 multi-advisor &amp; $199 white-label release notices."
    )
    faqs = "\n".join(f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>' for f in ta["faqs"])
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; For Travel Advisors</div>
<h1>{esc(ta['h1'])}</h1>
<div class="meta"><span class="badge tier-a">Updated {esc(site['updated_date'])}</span> Client-Ready Embarkation &amp; Disembarkation Handouts (6 US Ports)</div>
<div class="answer-box"><strong>Built for Advisors Who Charge Planning Fees</strong>{esc(ta['quick_answer'])}</div>

<h2>What Is Included in the 6-Port Advisor License ($49 - $99)</h2>
<div class="grid">{cards}</div>

<div class="firewall-box">
  <h3 style="margin-top:0">Instant Digital License via Payhip (Direct Delivery)</h3>
  <p style="margin:0;font-size:13.5px">Single-Advisor License: <strong>$49</strong> (unlimited booked clients, quarterly tariff refreshes). Multi-Advisor Agency License: <strong>$99</strong>. <strong>White-Label Agency Briefs &amp; Quarterly CDS Data Feed ($199/yr):</strong> co-branded port sheets with your agency logo plus quarterly tariff updates—inquire via <a href="https://webmaster-kazu.com/" target="_blank" rel="noopener noreferrer">webmaster-kazu.com &nearr;</a>.</p>
  <p style="margin:10px 0 0">
    <a class="cta" style="margin:0 8px 0 0" href="{esc(site.get('payhip_urls', {}).get('travel-agent-license', site['payhip_store_url']))}" target="_blank" rel="sponsored noopener noreferrer">Get Single-Advisor License on Payhip ($49) &nearr;</a>
    <a class="cta-sec" style="margin:0" href="{esc(rel_url(base_path, 'dossiers'))}">Inspect Single-Port Sample &rarr;</a>
  </p>
</div>

{ta_alert_html}

<h2>Frequently Asked Questions</h2>
{faqs}
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": ta["page_title"], "url": url, "dateModified": site["updated_date"]},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)}, {"@type": "ListItem", "position": 2, "name": "For Travel Advisors", "item": url}]},
            {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in ta["faqs"]]}
        ]
    }
    return render_shell(site=site, base_path=base_path, title=ta["page_title"], desc=ta["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_dossiers_page(site: dict, base_path: str, doss: dict) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "dossiers")
    cards = []
    for p in doss["products"]:
        ch_list = "".join(f"<li>{esc(c)}</li>" for c in p["chapters"])
        feat_cls = " featured" if p["id"] == "us-6port-bundle" else ""
        cards.append(
            f'<article class="dossier-card{feat_cls}" id="{esc(p["id"])}">'
            f'<div>'
            f'<span class="badge {esc(p["badge_cls"])}">{esc(p["badge_label"])}</span>'
            f'<h3 style="margin-top:4px">{esc(p["title"])}</h3>'
            f'<div class="dossier-price">{esc(p["price"])}</div>'
            f'<div style="font-size:12.5px;color:var(--muted);margin-bottom:8px"><strong>Best for:</strong> {esc(p["audience"])}</div>'
            f'<ul style="padding-left:18px;font-size:13px;margin:0 0 12px">{ch_list}</ul>'
            f'</div>'
            f'<div style="display:flex;flex-wrap:wrap;gap:8px">'
            f'<a class="cta" style="margin:0" href="{esc(p["payhip_url"])}" target="_blank" rel="sponsored noopener noreferrer">{esc(p["cta_label"])} &nearr;</a>'
            f'<a class="cta-sec" style="margin:0" href="{esc(p["preview_url"])}">Teaser Preview</a>'
            f'</div>'
            f'</article>'
        )

    fvp_rows = "".join(
        f"<tr><td><strong>{esc(r['feature'])}</strong></td><td>{esc(r['free_web'])}</td><td><strong>{esc(r['paid_pdf'])}</strong></td></tr>"
        for r in doss.get("free_vs_paid", [])
    )
    alert_html = render_email_alert_box("all_6", "/dossiers/")
    faqs = "\n".join(f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>' for f in doss["faqs"])
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; Printable Port Exit Dossiers (PDF)</div>
<h1>{esc(doss['h1'])}</h1>
<div class="meta"><span class="badge tier-a">Direct via Payhip · Instant PDF Download</span> <span class="badge tier-b">Audited {esc(site['updated_date'])} &middot; Next review: {esc(site.get('next_review_date', '2027-03-16'))}</span></div>
<div class="answer-box"><strong>Why Not a 45-Page Generic Planner?</strong>{esc(doss['quick_answer'])}</div>

<h2>Choose Your Edition (Value Ladder: $19 Best Value Bundle &rarr; $49 Advisor License &rarr; $9 Entry)</h2>
<div class="grid">{''.join(cards)}</div>

<h2>Exact Difference: What's Free on This Site vs. What's in the Paid PDFs</h2>
<p>We believe in complete clarity before checkout—all verified port facts and open CSVs remain free on the web, while paid PDFs provide the printable carry-on checklists, fill-in worksheets, and commercial client rights:</p>
<table>
  <thead><tr><th style="width:28%">Feature</th><th style="width:34%">Free Web Port Guides</th><th>Paid Printable PDF Dossiers</th></tr></thead>
  <tbody>{fvp_rows}</tbody>
</table>

<section class="card" style="margin:18px 0;border-left:4px solid #0b5d7a;background:#f8fafc">
  <span class="badge tier-b">Recurring Option · Quarterly Tariff Updates ($29/yr)</span>
  <h3 style="margin:4px 0">Sailing Multiple Times in 2027? Quarterly Audit Updates</h3>
  <p style="margin:0;font-size:13.5px">Port garage rates, Luggage Valet airlines, and terminal openings shift every quarter. All $19 6-port bundle buyers receive free v1.x minor refreshes; frequent cruisers and agencies wanting scheduled quarterly diff briefs ($29/yr) or white-label agency editions ($199/yr) can join the alert list below or inquire via <a href="https://webmaster-kazu.com/" target="_blank" rel="noopener noreferrer">webmaster-kazu.com &nearr;</a>.</p>
</section>

{alert_html}

<div class="firewall-box">
  <strong>Editorial Independence &amp; Disclosure:</strong> {esc(site['commercial_disclosure'])}
</div>

<h2>Frequently Asked Questions</h2>
{faqs}
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": doss["page_title"], "url": url, "dateModified": site["updated_date"]},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)}, {"@type": "ListItem", "position": 2, "name": "PDF Dossiers", "item": url}]},
            {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in doss["faqs"]]}
        ]
    }
    return render_shell(site=site, base_path=base_path, title=doss["page_title"], desc=doss["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_dossier_teaser_preview(site: dict, port: dict, products_by_id: dict) -> str:
    """Teaser Preview Sample ONLY (NO full paid chapters, NO print-to-PDF giveaway, NO Chapter 7 checklist text!).
    Protected by noindex,follow + canonical to /ports/{slug}/ and verified by audit_preview_leak()."""
    bundle = products_by_id["us-6port-bundle"]
    single = products_by_id.get(port.get("dossier_ref", ""), bundle)
    advisor = products_by_id["travel-agent-license"]
    eight_day = port["parking_daily_usd"] * 8

    # Show ONLY the first 2 rows of Chapter 1 as a sample excerpt
    excerpt_rows = "".join(
        f"<tr><td><strong>{esc(t['stage'])}</strong></td><td>{esc(t['event'])}</td><td>{esc(t['note'])}</td></tr>"
        for t in port["timeline_steps"][:2]
    )
    single_cta = (
        f'<a class="btn-sec" href="{esc(single["payhip_url"])}" target="_blank" rel="sponsored noopener noreferrer">Single Port PDF ({esc(single["price"])}) &nearr;</a>'
        if single["id"] != "us-6port-bundle" else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en-US">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(port['name'])} Dossier Preview Sample (2027 Edition) | {esc(site['name'])}</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{esc(site['domain'].rstrip('/'))}/ports/{esc(port['slug'])}/">
<style>
*{{box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:#0f172a;background:#f8fafc;line-height:1.58;margin:0;padding:24px 18px 56px}}
.wrap{{max-width:820px;margin:0 auto}}
.topbar{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;background:#0b2538;color:#fff;padding:12px 16px;border-radius:10px;margin-bottom:18px;font-size:13.5px}}
.topbar a{{color:#bae6fd;font-weight:700;text-decoration:none}}
.topbar a:hover{{text-decoration:underline}}
.hero{{background:#fff;border:1px solid #cbd5e1;border-top:4px solid #0b5d7a;border-radius:10px;padding:18px 20px;margin-bottom:16px}}
.eyebrow{{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:#0b5d7a}}
h1{{margin:5px 0 6px;font-size:24px;line-height:1.25}}
h2{{font-size:17px;color:#0b2538;border-bottom:1.5px solid #cbd5e1;padding-bottom:4px;margin:22px 0 9px}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #cbd5e1;margin:10px 0;font-size:13px}}
th,td{{border:1px solid #cbd5e1;padding:8px 9px;text-align:left;vertical-align:top}}
th{{background:#eef5f9;color:#0b2538}}
.toc-list{{background:#fff;border:1px solid #cbd5e1;border-radius:9px;padding:14px 18px 14px 32px;margin:10px 0;font-size:13.5px}}
.toc-list li{{margin:5px 0}}
.tag-free{{display:inline-block;background:#dcfce7;color:#166534;font-size:11px;font-weight:700;padding:1px 7px;border-radius:99px;margin-left:6px}}
.tag-pdf{{display:inline-block;background:#fef3c7;color:#92400e;font-size:11px;font-weight:700;padding:1px 7px;border-radius:99px;margin-left:6px}}
.locked-box{{position:relative;background:#fff;border:2px dashed #0b5d7a;border-radius:10px;padding:18px;margin:14px 0;overflow:hidden}}
.blur-mock{{filter:blur(4px);user-select:none;pointer-events:none;opacity:.55;font-size:13px;line-height:1.7}}
.lock-overlay{{position:relative;z-index:2;background:rgba(255,255,255,.94);border:1px solid #cbd5e1;border-radius:9px;padding:14px 16px;margin-top:-78px;text-align:center;box-shadow:0 6px 20px rgba(15,23,42,.10)}}
.cta-row{{display:flex;flex-wrap:wrap;gap:9px;justify-content:center;margin-top:12px}}
.btn-pri{{display:inline-block;background:#0b5d7a;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;font-weight:700;font-size:13.5px}}
.btn-pri:hover{{opacity:.92}}
.btn-sec{{display:inline-block;background:#fff;color:#0b2538;border:1.5px solid #0b2538;padding:9px 14px;border-radius:8px;text-decoration:none;font-weight:700;font-size:13px}}
.btn-sec:hover{{background:#f1f5f9}}
.note{{font-size:12.5px;color:#475569;margin-top:14px}}
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <span><strong>Preview Sample Only</strong> &middot; {esc(port['name'])} Dossier ({esc(site['updated_date'])} Edition)</span>
    <span><a href="/ports/{esc(port['slug'])}/">&larr; Back to Free {esc(port['name'])} Web Guide</a> &middot; <a href="/dossiers/">All 4 PDFs</a></span>
  </div>

  <div class="hero">
    <div class="eyebrow">Port Exit Atlas · Inside Look (Sample Excerpt)</div>
    <h1>{esc(port['name'])} ({esc(port['state'])}) Disembarkation Dossier — Sample Preview</h1>
    <p style="margin:0;font-size:13.5px;color:#475569">
      Audited <strong>{esc(port['verified_date'])}</strong> &middot; Primary Airport: <strong>{esc(port['airport_name'])}</strong> ({esc(port['airport_distance_mi'])} mi · {esc(port['airport_drive_min'])}) &middot; 7-Night Parking Reference: <strong>${eight_day}</strong> (8 billable days).
    </p>
  </div>

  <h2>What's Free on the Web vs. Included in the Paid PDF</h2>
  <table>
    <thead><tr><th>Item</th><th>Free Web Guide</th><th>Paid Downloadable PDF</th></tr></thead>
    <tbody>
      <tr><td><strong>Verified Port Facts &amp; 8-Day Tariffs</strong></td><td>100% Free at /ports/{esc(port['slug'])}/</td><td>Formatted offline US Letter audit tables</td></tr>
      <tr><td><strong>Tear-Out 1-Page Carry-On Checklist (Ch. 7)</strong></td><td>Not included on web pages</td><td><strong>Included</strong> (print 1 page for carry-on pouch)</td></tr>
      <tr><td><strong>Fill-In Flight &amp; Group Cost-Split Worksheets</strong></td><td>Web calculator only (needs signal)</td><td><strong>Included</strong> + free v1.x Payhip tariff updates</td></tr>
    </tbody>
  </table>

  <h2>7-Chapter Table of Contents (Full PDF Structure)</h2>
  <ol class="toc-list">
    <li><strong>Chapter 1:</strong> Disembarkation Clocks &amp; Timeline ({esc(port['name'])}) <span class="tag-free">Excerpt Below</span></li>
    <li><strong>Chapter 2:</strong> Luggage Valet Audit (Official vs. Reported vs. Contradictions) <span class="tag-pdf">Full PDF</span></li>
    <li><strong>Chapter 3:</strong> Terminal Layout, 8-Day Garage Billing Math &amp; Payment Rules <span class="tag-pdf">Full PDF</span></li>
    <li><strong>Chapter 4:</strong> Observed Transfer Ranges &amp; Accessibility / WAV Verification Notes <span class="tag-pdf">Full PDF</span></li>
    <li><strong>Chapter 5:</strong> Same-Day {esc(port['airport_code'])} Flight Back-Calculation Worksheet <span class="tag-pdf">Full PDF</span></li>
    <li><strong>Chapter 6:</strong> Primary Sources, Audit Change Log &amp; Open Tier D Gaps <span class="tag-pdf">Full PDF</span></li>
    <li><strong>Chapter 7:</strong> Tear-Out 1-Page Printable {esc(port['name'])} Carry-On Checklist <span class="tag-pdf">PDF Exclusive</span></li>
  </ol>

  <h2>Sample Excerpt — Chapter 1 (First 2 Milestones)</h2>
  <table>
    <thead><tr><th style="width:20%">Window</th><th style="width:30%">Milestone</th><th>Operational Reality</th></tr></thead>
    <tbody>{excerpt_rows}</tbody>
  </table>

  <h2>Locked Preview — Chapter 7: One-Page Printable Carry-On Checklist</h2>
  <div class="locked-box">
    <div class="blur-mock" aria-hidden="true">
      <strong>{esc(port['name'])} ONE-PAGE CARRY-ON SHEET</strong> — Ship: _______ | Terminal: _____ | Flight ({esc(port['airport_code'])}): _____<br>
      [ ] Confirm exact pier ramp &amp; terminal side 48 hours before arrival...<br>
      [ ] Pack required payment method for N+1 day garage billing and save entry ticket...<br>
      [ ] Photograph garage level, row letter, and elevator before check-in...<br>
      [ ] Lock in Self-Assist vs. Standard Tag clock by Day 5 against airport TSA buffer...<br>
      [ ] Record your 3 actual timestamps (walked off / bags in hand / curb departure)...
    </div>
    <div class="lock-overlay">
      <div style="font-size:15px;font-weight:800;color:#0b2538">Full 7-Chapter PDF &amp; Printable 1-Page Carry-On Checklist</div>
      <p style="margin:5px 0 0;font-size:13px;color:#475569">Instant US Letter PDF download via Payhip — zero account signup, direct download, plus free v1.x tariff refresh updates.</p>
      <div class="cta-row">
        <a class="btn-pri" href="{esc(bundle['payhip_url'])}" target="_blank" rel="sponsored noopener noreferrer">Best Value: All 6 US Ports Bundle ($19) &nearr;</a>
        {single_cta}
        <a class="btn-sec" href="{esc(advisor['payhip_url'])}" target="_blank" rel="sponsored noopener noreferrer">Travel Advisor License ($49) &nearr;</a>
      </div>
    </div>
  </div>

  <p class="note"><strong>No pressure &amp; full transparency:</strong> Every official port tariff and comparison table remains free to read at <a href="/ports/{esc(port['slug'])}/">/ports/{esc(port['slug'])}/</a>. Only the formatted offline US Letter PDF, tear-out 1-page carry-on checklist, and fill-in worksheets are paid.</p>
</div>
</body>
</html>
"""

def export_benchmark_csv(dist_dir: Path, study: dict) -> None:
    out_dir = dist_dir / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "port_slug", "port_name", "reporting_period", "annual_passenger_movements",
        "annual_ship_calls", "avg_moves_per_call", "operating_months_per_year",
        "active_terminals", "moves_per_operating_month_k", "moves_per_terminal_per_op_month_k",
        "official_daily_parking_std_usd", "official_daily_parking_max_usd",
        "standardized_7nt_8day_parking_std_usd", "standardized_7nt_8day_parking_max_usd",
        "typical_offsite_8day_usd", "primary_airport", "luggage_valet_status", "primary_source_url"
    ]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames)
    w.writeheader()
    for r in study["rows"]:
        w.writerow({
            "port_slug": r["slug"],
            "port_name": r["port"],
            "reporting_period": r["period"],
            "annual_passenger_movements": r["annual_moves"],
            "annual_ship_calls": r["annual_calls"] if r["annual_calls"] is not None else "",
            "avg_moves_per_call": r["moves_per_call"] if r["moves_per_call"] is not None else "",
            "operating_months_per_year": r["op_months"],
            "active_terminals": r["terminals"],
            "moves_per_operating_month_k": r["moves_per_op_mo_k"],
            "moves_per_terminal_per_op_month_k": r["moves_per_term_op_mo_k"],
            "official_daily_parking_std_usd": r["daily_std"],
            "official_daily_parking_max_usd": r["daily_max"],
            "standardized_7nt_8day_parking_std_usd": r["eight_day_std"],
            "standardized_7nt_8day_parking_max_usd": r["eight_day_max"],
            "typical_offsite_8day_usd": r["offsite_8d"] if r["offsite_8d"] is not None else "",
            "primary_airport": r["airport"],
            "luggage_valet_status": r["valet"],
            "primary_source_url": r["source_url"],
        })
    (out_dir / "us-cruise-ports-benchmark-2026.csv").write_text(buf.getvalue(), encoding="utf-8")


def render_research_study_page(site: dict, base_path: str, study: dict) -> str:
    domain = site["domain"].rstrip("/")
    slug = study["slug"]
    url = abs_url(domain, base_path, "research", slug)
    csv_href = rel_url(base_path, "data", "us-cruise-ports-benchmark-2026.csv", trailing_slash=False)
    c1_src = rel_url(base_path, "charts", "chart-1-8day-parking-cost-2026.png", trailing_slash=False)
    c2_src = rel_url(base_path, "charts", "chart-2-congestion-pressure-normalized.png", trailing_slash=False)
    c3_src = rel_url(base_path, "charts", "chart-3-ship-wave-and-airport-distance.png", trailing_slash=False)

    findings_html = "\n".join(
        f'<section class="finding-card"><span class="badge tier-a">{esc(f["num"])}</span>'
        f'<h3 style="margin:4px 0">{esc(f["title"])}</h3><p style="margin:0">{esc(f["body"])}</p></section>'
        for f in study["findings"]
    )

    table_rows = []
    for r in study["rows"]:
        eight_lbl = f"${r['eight_day_std']}" if r["eight_day_max"] == r["eight_day_std"] else f"${r['eight_day_std']}–${r['eight_day_max']}"
        mpc = f"{r['moves_per_call']:,}" if r["moves_per_call"] is not None else "Unpublished"
        if r.get("moves_per_call_footnote"):
            mpc += f"<br><small>({esc(r['moves_per_call_footnote'])})</small>"
        off_lbl = f"~${r['offsite_8d']}" if r["offsite_8d"] else "Limited / Pre-book"
        table_rows.append(
            f"<tr>"
            f"<td><strong><a href=\"{esc(rel_url(base_path, 'ports', r['slug']))}\">{esc(r['port'])}</a></strong><br><small>{esc(r['period'])}</small></td>"
            f"<td>{r['annual_moves']:,}</td>"
            f"<td>{r['op_months']} mo / {r['terminals']} term.</td>"
            f"<td><strong>{r['moves_per_term_op_mo_k']}k</strong></td>"
            f"<td>{mpc}</td>"
            f"<td><strong>{eight_lbl}</strong><br><small>Off-site: {off_lbl}</small></td>"
            f"<td><a href=\"{esc(r['source_url'])}\" target=\"_blank\" rel=\"noopener noreferrer\">{esc(r['source_name'])} &nearr;</a></td>"
            f"</tr>"
        )

    caveat_items = "".join(f"<li>{esc(c)}</li>" for c in study["methodology_caveats"])
    faqs_html = "".join(f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>' for f in study["faqs"])
    s1_alert_html = render_email_alert_box("all_6", f"/research/{slug}/")

    embed_snippet = (
        f'<figure>\n'
        f'  <img src="{domain}/charts/chart-2-congestion-pressure-normalized.png" alt="2026 US Cruise Port Normalized Congestion Pressure per Terminal per Operating Month" loading="lazy" style="max-width:100%;height:auto">\n'
        f'  <figcaption>Chart by <a href="{url}">Port Exit Atlas (2026 US Cruise Port Benchmark)</a> using official Port Authority FY25/CY25 releases &amp; BTS framework.</figcaption>\n'
        f'</figure>'
    )

    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; <a href="{esc(rel_url(base_path, 'research'))}">Data Studies</a> &rsaquo; 2026 US Cruise Port Benchmark</div>
<h1>{esc(study['h1'])}</h1>
<div class="meta">
  <span class="badge tier-a">Published &amp; Audited {esc(study['published_date'])}</span>
  <span class="badge tier-b">Open Data Study · Free to Cite with Attribution Link</span>
  <a href="{esc(csv_href)}" download style="color:var(--accent);font-weight:700">Download Cleaned CSV &darr;</a>
</div>

<div class="answer-box"><strong>Executive Summary (Same-Ruler Comparison)</strong>{esc(study['quick_answer'])}</div>

<h2>3 Key Findings From Normalizing Official US Cruise Data</h2>
{findings_html}

<h2>1. Standardized 7-Night (8-Day) Official Parking Costs (Dec 2026)</h2>
<p>US cruise garages charge for both arrival and departure days, so a 7-night itinerary costs <strong>8 calendar days</strong>. Plotting all six ports on the same 8-day ruler highlights PortMiami's October 1, 2026 increase ($28–$35/day) alongside Seattle's seasonal peak ($34–$38/day).</p>
<figure class="chart-fig">
  <img src="{esc(c1_src)}" alt="Bar chart comparing standardized 8-day official parking costs for a 7-night cruise across 6 US homeports as of December 2026" width="1632" height="864" loading="eager" fetchpriority="high" decoding="async">
  <figcaption><strong>Chart 1:</strong> Standardized 7-night (8 billable days, pre-tax) official cruise port parking totals vs. typical off-site shuttle lots. Source: Port authority published tariffs audited {esc(study['published_date'])}. Free to republish with attribution link to this page.</figcaption>
</figure>

<h2>2. Annual Volume vs. Normalized Terminal Congestion Pressure</h2>
<p>Headline annual totals reward year-round, 10-terminal mega-ports and mask seasonal bottlenecks. Dividing official 2025 passenger movements by active operating months and terminal count puts all six homeports on one operational ruler—revealing why Seattle Pier 91/66 feels intensely congested during its compressed 6.5-month Alaska season.</p>
<figure class="chart-fig">
  <img src="{esc(c2_src)}" alt="Two-panel chart comparing raw annual cruise passenger movements against normalized congestion pressure per terminal per operating month across 6 US ports" width="1792" height="832" loading="lazy" decoding="async">
  <figcaption><strong>Chart 2:</strong> Left panel shows raw 2025 official passenger movements (millions); right panel normalizes by active operating months and terminal count (thousands of movements per terminal per active month). Sources: Official Port Authority FY25/CY25 releases paired with the BTS federal benchmark framework.</figcaption>
</figure>

<h2>3. Ship Wave Intensity (Moves per Call) vs. Airport Distance</h2>
<p>Disembarkation morning strategy splits along two physical axes: how many passengers exit each ship call, and how many miles separate the pier from the primary airport. Long-corridor mega-ship ports (Port Canaveral 45 mi to MCO; Galveston 43 mi to HOU) favor drive-in garages or pre-booked shuttles, while short-hop ports (Port Everglades 3.2 mi to FLL; PortMiami 8.5 mi to MIA) favor metered taxis over per-person buses.</p>
<figure class="chart-fig">
  <img src="{esc(c3_src)}" alt="Scatter chart plotting average passenger movements per ship call against miles to primary airport for Port Canaveral, Galveston, PortMiami, Seattle, and Port of Los Angeles" width="1600" height="832" loading="lazy" decoding="async">
  <figcaption><strong>Chart 3:</strong> Average passenger movements per ship call vs. distance to primary airport. Port Everglades is intentionally excluded from the Y-axis because cruise-only ship calls were not published with its preliminary FY2025 total (missing denominators are never guessed).</figcaption>
</figure>

<h2>Complete Standardized Benchmark Dataset (FY2025 / CY2025 + Dec 2026 Tariffs)</h2>
<table>
  <thead>
    <tr>
      <th>Cruise Port &amp; Period</th>
      <th>Annual Moves</th>
      <th>Op. Months / Terminals</th>
      <th>Moves / Term. / Op. Mo.</th>
      <th>Avg. Moves / Ship Call</th>
      <th>8-Day Official Parking</th>
      <th>Primary Official Source</th>
    </tr>
  </thead>
  <tbody>{''.join(table_rows)}</tbody>
</table>
<p><a class="cta" href="{esc(csv_href)}" download>Download Normalized Benchmark CSV (us-cruise-ports-benchmark-2026.csv)</a></p>

<h2>Methodology, BTS Open-Data Context &amp; Normalization Caveats</h2>
<div class="card">
  <p style="margin-top:0"><strong>{esc(study['bts_context_note'])}</strong></p>
  <ul style="margin-bottom:0">{caveat_items}</ul>
</div>

<h2>Embed &amp; Cite This Study (Free for Journalists, Bloggers &amp; Researchers)</h2>
<div class="card">
  <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px">
    <strong>HTML Embed Code (Chart 2 — Normalized Congestion Pressure)</strong>
    <button type="button" class="copy-btn" id="copyEmbedBtn">Copy Embed Code</button>
  </div>
  <p style="margin:0 0 8px;font-size:13px;color:var(--muted)">You are welcome to embed or republish any chart or table from this benchmark with a visible attribution link to <span class="mono">{esc(url)}</span>.</p>
  <pre class="embed-pre" id="embedCodePre">{esc(embed_snippet)}</pre>
</div>

<section class="firewall-box" aria-label="Optional Printable Port Exit Dossiers">
  <div><span class="badge tier-c">Independent &amp; Reader-Funded · Optional Printable PDFs</span></div>
  <h3 style="margin:6px 0 4px">Want Printable 1-Page Checklists &amp; Same-Day Flight Worksheets for These 6 Ports?</h3>
  <p style="margin:0;font-size:13px;color:#92400e">This benchmark study and CSV remain 100% free. Optional printable PDF dossiers ($9 single port / $19 6-port bundle / $49 travel advisor license) fund independent port audits with zero sponsored rankings.</p>
  <p style="margin:8px 0 0;display:flex;flex-wrap:wrap;gap:10px"><a class="cta" style="margin:0" href="{esc(site.get('payhip_urls', {}).get('us-6port-bundle', rel_url(base_path, 'dossiers')))}" target="_blank" rel="sponsored noopener noreferrer">Get 6-Port Bundle PDF on Payhip ($19) &nearr;</a><a class="cta-sec" style="margin:0" href="{esc(rel_url(base_path, 'research', 'parking-vs-airport-cost-per-mile-2027'))}">Read Study #2: 8-Day Parking vs. Airport $/Mile &rarr;</a>
    <a class="cta-sec" style="margin:0" href="{esc(rel_url(base_path, 'dossiers'))}">Inspect All 4 Dossiers ($9–$49) &rarr;</a></p>
</section>

<h2>Frequently Asked Questions</h2>
{faqs_html}
{s1_alert_html}
<script>
(function(){{
  "use strict";
  var btn = document.getElementById("copyEmbedBtn");
  var pre = document.getElementById("embedCodePre");
  if(btn && pre){{
    btn.addEventListener("click", function(){{
      if(navigator.clipboard && navigator.clipboard.writeText){{
        navigator.clipboard.writeText(pre.textContent || "").then(function(){{
          btn.textContent = "Copied Embed HTML!";
          setTimeout(function(){{ btn.textContent = "Copy Embed Code"; }}, 1800);
        }});
      }}
    }});
  }}
}})();
</script>
"""

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": study["h1"],
                "description": study["meta_description"],
                "url": url,
                "datePublished": study["published_date"],
                "dateModified": study["published_date"],
                "image": [
                    abs_url(domain, base_path, "charts", "chart-1-8day-parking-cost-2026.png", trailing_slash=False),
                    abs_url(domain, base_path, "charts", "chart-2-congestion-pressure-normalized.png", trailing_slash=False),
                    abs_url(domain, base_path, "charts", "chart-3-ship-wave-and-airport-distance.png", trailing_slash=False),
                ],
                "author": {"@type": "Person", "name": "Kazutaka Kobayashi", "url": "https://webmaster-kazu.com/"},
                "publisher": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
            },
            {
                "@type": "Dataset",
                "name": "2026 US Cruise Port Costs & Normalized Congestion Benchmark Dataset",
                "description": study["meta_description"],
                "url": url,
                "dateModified": study["published_date"],
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "temporalCoverage": "2025/2026",
                "isAccessibleForFree": True,
                "creator": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
                "distribution": [
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": abs_url(domain, base_path, "data", "us-cruise-ports-benchmark-2026.csv", trailing_slash=False)}
                ],
                "variableMeasured": [
                    "Standardized 8-Day Official Parking Cost (USD)",
                    "Passenger Movements per Terminal per Operating Month",
                    "Average Passenger Movements per Ship Call"
                ]
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "2026 US Cruise Port Benchmark", "item": url},
                ]
            },
            {
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in study["faqs"]]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=study["seo_title"], desc=study["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body, og_image=abs_url(domain, base_path, "charts", "chart-2-congestion-pressure-normalized.png", trailing_slash=False), og_image_w=1792, og_image_h=832)


def export_cost_per_mile_csv(dist_dir: Path, study: dict) -> None:
    out_dir = dist_dir / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "port_slug", "port_name", "primary_airport", "airport_distance_mi", "typical_drive_min",
        "official_daily_parking_std_usd", "official_daily_parking_max_usd",
        "standardized_7nt_8day_parking_std_usd", "standardized_7nt_8day_parking_max_usd",
        "typical_offsite_8day_usd", "rideshare_one_way_low_usd", "rideshare_one_way_mid_usd",
        "rideshare_one_way_high_usd", "rideshare_cost_per_mile_mid_usd", "rideshare_round_trip_mid_usd",
        "best_budget_2pax_mode", "best_budget_2pax_one_way_usd", "best_budget_2pax_round_trip_usd",
        "best_budget_2pax_cost_per_mile_usd", "parking_to_rideshare_rt_ratio", "primary_source_url"
    ]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames)
    w.writeheader()
    for r in study["rows"]:
        w.writerow({
            "port_slug": r["slug"],
            "port_name": r["port"],
            "primary_airport": r["airport"],
            "airport_distance_mi": r["dist_mi"],
            "typical_drive_min": r["drive_min"],
            "official_daily_parking_std_usd": r["daily_std"],
            "official_daily_parking_max_usd": r["daily_max"],
            "standardized_7nt_8day_parking_std_usd": r["eight_day_std"],
            "standardized_7nt_8day_parking_max_usd": r["eight_day_max"],
            "typical_offsite_8day_usd": r["offsite_8d"] if r["offsite_8d"] is not None else "",
            "rideshare_one_way_low_usd": r["rideshare_ow_low"],
            "rideshare_one_way_mid_usd": r["rideshare_ow_mid"],
            "rideshare_one_way_high_usd": r["rideshare_ow_high"],
            "rideshare_cost_per_mile_mid_usd": r["rideshare_cpm_mid"],
            "rideshare_round_trip_mid_usd": r["rideshare_rt_mid"],
            "best_budget_2pax_mode": r["budget_mode"],
            "best_budget_2pax_one_way_usd": r["budget_2pax_ow"],
            "best_budget_2pax_round_trip_usd": r["budget_2pax_rt"],
            "best_budget_2pax_cost_per_mile_usd": r["budget_cpm_2pax"],
            "parking_to_rideshare_rt_ratio": r["park_rs_ratio"],
            "primary_source_url": r["source_url"],
        })
    (out_dir / "us-cruise-parking-vs-airport-cost-per-mile-2027.csv").write_text(buf.getvalue(), encoding="utf-8")


def render_research_hub_page(site: dict, base_path: str, s1: dict, s2: dict) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "research")
    title = f"US Cruise Port Open-Data Studies (2027) | {site['name']}"
    desc = "Original US cruise port data studies with CC-BY 4.0 charts & CSVs: 8-day parking vs. airport $/mile and normalized seasonal terminal congestion."

    s1_href = rel_url(base_path, "research", s1["slug"])
    s2_href = rel_url(base_path, "research", s2["slug"])
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; Open-Data Studies</div>
<h1>US Cruise Port Open-Data Studies &amp; Benchmarks</h1>
<div class="meta"><span class="badge tier-a">Audited {esc(site['updated_date'])}</span> <span class="badge tier-b">CC-BY 4.0 Charts &amp; CSVs · Free to Cite with Attribution Link</span></div>
<div class="answer-box"><strong>Same-Ruler Methodology</strong>Every study below normalizes fragmented US port authority tariffs, BTS federal baselines, and audited transfer ranges onto one standardized ruler—published with high-resolution charts, open CSV downloads, and transparent caveats.</div>

<div class="grid">
  <article class="card" style="border-top:4px solid #0b5d7a">
    <span class="badge tier-a">New · 2027 Cost Study</span>
    <span class="badge tier-b">3 Charts + Interactive Break-Even + CSV</span>
    <h3><a href="{esc(s2_href)}">{esc(s2['h1'])}</a></h3>
    <p>{esc(s2['quick_answer'])}</p>
    <p><a class="cta" href="{esc(s2_href)}">Read Cost-per-Mile &amp; 8-Day Parking Study &rarr;</a></p>
  </article>
  <article class="card" style="border-top:4px solid #0f766e">
    <span class="badge tier-b">Volume &amp; Congestion Study</span>
    <span class="badge tier-b">3 Charts + CSV</span>
    <h3><a href="{esc(s1_href)}">{esc(s1['h1'])}</a></h3>
    <p>{esc(s1['quick_answer'])}</p>
    <p><a class="cta" style="background:#0f766e" href="{esc(s1_href)}">Read Volume &amp; Seasonal Congestion Benchmark &rarr;</a></p>
  </article>
</div>

<div class="card" style="background:#f8fafc">
  <strong>Also Available:</strong> Download all four open CSV/JSON files (CDS 1.1 Curb Audit, 6-Port Congestion Benchmark, Cost-per-Mile Dataset, and 2027 Source Conflict Ledger) on our <a href="{esc(rel_url(base_path, 'data-export'))}">Open Data Export page &rarr;</a>.
</div>
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "name": title, "description": desc, "url": url, "dateModified": site["updated_date"]},
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "Open-Data Studies", "item": url},
                ]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=title, desc=desc, canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_cost_per_mile_study_page(site: dict, base_path: str, study: dict) -> str:
    domain = site["domain"].rstrip("/")
    slug = study["slug"]
    url = abs_url(domain, base_path, "research", slug)
    csv_href = rel_url(base_path, "data", "us-cruise-parking-vs-airport-cost-per-mile-2027.csv", trailing_slash=False)
    c4_src = rel_url(base_path, "charts", "chart-4-airport-cost-per-mile-2027.png", trailing_slash=False)
    c5_src = rel_url(base_path, "charts", "chart-5-8day-parking-vs-roundtrip-transfer-2027.png", trailing_slash=False)
    c6_src = rel_url(base_path, "charts", "chart-6-parking-to-transfer-ratio-2027.png", trailing_slash=False)

    findings_html = "\n".join(
        f'<section class="finding-card"><span class="badge tier-a">{esc(f["num"])}</span>'
        f'<h3 style="margin:4px 0">{esc(f["title"])}</h3><p style="margin:0">{esc(f["body"])}</p></section>'
        for f in study["findings"]
    )

    table_rows = []
    for r in study["rows"]:
        eight_lbl = f"${r['eight_day_std']}" if r["eight_day_max"] == r["eight_day_std"] else f"${r['eight_day_std']}–${r['eight_day_max']}"
        ratio_cls = "tier-a" if r["park_rs_ratio"] < 1.0 else "tier-d"
        table_rows.append(
            f"<tr>"
            f"<td><strong><a href=\"{esc(rel_url(base_path, 'ports', r['slug']))}\">{esc(r['port'])}</a></strong><br><small>{esc(r['airport'])} · {r['dist_mi']} mi (~{r['drive_min']}m)</small></td>"
            f"<td><strong>{eight_lbl}</strong><br><small>${r['daily_std']}/day × 8d</small></td>"
            f"<td><strong>${r['rideshare_cpm_mid']:.2f}/mi</strong><br><small>${r['rideshare_ow_low']}–${r['rideshare_ow_high']} OW (${r['rideshare_rt_mid']} RT)</small></td>"
            f"<td><strong>${r['budget_cpm_2pax']:.2f}/mi</strong><br><small>{esc(r['budget_mode'])} (${r['budget_2pax_rt']} RT)</small></td>"
            f"<td><span class=\"badge {ratio_cls}\">{r['park_rs_ratio']:.2f}x</span><br><small>{esc(r['verdict'])}</small></td>"
            f"<td><a href=\"{esc(r['source_url'])}\" target=\"_blank\" rel=\"noopener noreferrer\">{esc(r['source_name'])} &nearr;</a></td>"
            f"</tr>"
        )

    caveat_items = "".join(f"<li>{esc(c)}</li>" for c in study["methodology_caveats"])
    faqs_html = "".join(f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>' for f in study["faqs"])
    s2_alert_html = render_email_alert_box("all_6", f"/research/{slug}/")

    embed_snippet = (
        f'<figure>\n'
        f'  <img src="{domain}/charts/chart-6-parking-to-transfer-ratio-2027.png" alt="The 30-Mile Break-Even Rule: 8-Day Official Cruise Parking vs. Round-Trip Airport Rideshare Ratio Across 6 US Ports" loading="lazy" style="max-width:100%;height:auto">\n'
        f'  <figcaption>Chart by <a href="{url}">Port Exit Atlas (2027 US Cruise Parking vs. Airport Cost-per-Mile Study)</a> using official port tariffs &amp; audited Dec 2026 transfer ranges.</figcaption>\n'
        f'</figure>'
    )

    calc_rows_json = json.dumps([
        {
            "name": r["port"],
            "slug": r["slug"],
            "airport": r["airport"],
            "dist": r["dist_mi"],
            "daily": r["daily_std"],
            "rsOw": r["rideshare_ow_mid"],
            "budgetMode": r["budget_mode"],
            "budgetOw2": r["budget_2pax_ow"],
            "isPerPerson": r["slug"] in ("port-canaveral", "port-of-galveston", "seattle-pier-91")
        }
        for r in study["rows"]
    ], ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; <a href="{esc(rel_url(base_path, 'research'))}">Data Studies</a> &rsaquo; 8-Day Parking vs. Airport Cost per Mile (2027)</div>
<h1>{esc(study['h1'])}</h1>
<div class="meta">
  <span class="badge tier-a">Audited {esc(study['published_date'])}</span>
  <span class="badge tier-b">Next review: {esc(site.get('next_review_date', '2027-03-16'))}</span>
  <span class="badge tier-b">CC-BY 4.0 · Free to Cite with Attribution Link</span>
  <a href="{esc(csv_href)}" download style="color:var(--accent);font-weight:700">Download Cleaned CSV &darr;</a>
</div>

<div class="answer-box"><strong>Executive Summary (Same-Ruler Comparison)</strong>{esc(study['quick_answer'])}</div>

<h2>3 Key Findings From Comparing 8-Day Parking vs. Airport Cost per Mile</h2>
{findings_html}

<h2>1. The Short-Hop Paradox: Airport Transfer Cost per Mile ($/mi)</h2>
<p>Looking only at total dollars hides how steeply short urban port transfers charge per mile. Dividing one-way transfer fares by airport distance reveals that <strong>Port Everglades ($9.38/mi rideshare, $6.25/mi taxi)</strong> costs over <strong>4x more per mile</strong> than <strong>Galveston ($2.09/mi)</strong> or <strong>Port Canaveral ($2.40/mi)</strong>, while <strong>Seattle's Free Port Valet + Link Light Rail ($1.14/mi for 2 cruisers)</strong> delivers the lowest per-mile cost in America.</p>
<figure class="chart-fig">
  <img src="{esc(c4_src)}" alt="Grouped horizontal bar chart comparing one-way airport transfer cost per mile across 6 US cruise homeports for rideshare vs lowest-cost 2-cruiser alternatives" width="1664" height="880" loading="eager" fetchpriority="high" decoding="async">
  <figcaption><strong>Chart 1:</strong> Standardized one-way airport transfer cost per mile ($/mi) for 2 cruisers (pre-tip). Sources: Port authority distances &amp; audited Dec 16, 2026 transfer ranges. Free to republish with attribution link.</figcaption>
</figure>

<h2>2. 7-Night Showdown: 8-Day Official Parking vs. Round-Trip Transfers</h2>
<p>Because US cruise garages charge for <strong>both embarkation and disembarkation days</strong>, a 7-night cruise equals <strong>8 billable calendar days</strong>. Plotting 8-day official garage totals side by side with round-trip airport transfers shows why driving and parking is a money-loser at Miami ($224–$280 vs. $74 RT taxi), Seattle ($272–$304 vs. $40 RT rail), and Fort Lauderdale ($160 vs. $40 RT taxi), yet beats Uber/Lyft at Port Canaveral ($160 vs. $216 RT) and Galveston ($152 vs. $180 RT).</p>
<figure class="chart-fig">
  <img src="{esc(c5_src)}" alt="Bar chart comparing 8-day official cruise port parking against round-trip Uber/Lyft and best budget airport transfers for 2 cruisers on a 7-night cruise" width="1696" height="896" loading="lazy" decoding="async">
  <figcaption><strong>Chart 2:</strong> Total 7-night round-trip ground cost (8 billable parking days vs. 2x one-way rideshare midpoint and best 2-cruiser alternative, pre-tax/pre-tip). PortMiami reflects the Oct 1, 2026 hike ($28/day standard; $35/day Garage AA/B).</figcaption>
</figure>

<h2>3. The 30-Mile Break-Even Rule (Parking-to-Rideshare Ratio)</h2>
<p>Dividing <strong>8-Day Official Parking by Round-Trip Airport Rideshare</strong> produces a single ratio: below <strong>1.0x</strong>, official port parking beats round-trip Uber/Lyft; above <strong>1.0x</strong>, taking rideshare, taxi, or rail saves money.</p>
<figure class="chart-fig">
  <img src="{esc(c6_src)}" alt="Scatter plot showing the 30-mile break-even rule: 8-day official cruise parking divided by round-trip rideshare ratio plotted against miles to the primary airport" width="1632" height="832" loading="lazy" decoding="async">
  <figcaption><strong>Chart 3:</strong> Ratio of standardized 8-day official parking to round-trip Uber/Lyft midpoint vs. airport distance (miles). Every short/mid-corridor port (&lt;25 mi) sits above 1.0x; both 40+ mile ports (Galveston 0.84x, Port Canaveral 0.74x) fall below 1.0x.</figcaption>
</figure>

<h2>Interactive Break-Even Tester: Adjust Cruise Nights &amp; Party Size</h2>
<section class="card" aria-label="Interactive N+1 Day Parking vs Transfer Break-Even Tester">
  <div style="display:flex;flex-wrap:wrap;gap:14px;align-items:end;margin-bottom:12px">
    <div>
      <label for="cpmNights" style="display:block;font-size:12px;font-weight:700;color:var(--muted);margin-bottom:4px">Cruise Length (Parking = N+1 Days)</label>
      <select id="cpmNights" style="padding:7px 10px;border:1px solid #cbd5e1;border-radius:7px;font-size:13.5px">
        <option value="4">4 Nights (5 Billable Days)</option>
        <option value="7" selected>7 Nights (8 Billable Days)</option>
        <option value="10">10 Nights (11 Billable Days)</option>
        <option value="14">14 Nights (15 Billable Days)</option>
      </select>
    </div>
    <div>
      <label for="cpmPax" style="display:block;font-size:12px;font-weight:700;color:var(--muted);margin-bottom:4px">Travelers in Party</label>
      <select id="cpmPax" style="padding:7px 10px;border:1px solid #cbd5e1;border-radius:7px;font-size:13.5px">
        <option value="1">1 Cruiser</option>
        <option value="2" selected>2 Cruisers</option>
        <option value="4">4 Cruisers (XL / Family)</option>
        <option value="6">6 Cruisers (Van / 2 Cars)</option>
      </select>
    </div>
    <div id="cpmCalcNote" style="font-size:12.5px;color:var(--muted);font-weight:600"></div>
  </div>
  <table>
    <thead>
      <tr>
        <th>Port (Airport · Miles)</th>
        <th>Official Parking (N+1 Days)</th>
        <th>Est. RT Rideshare (Your Party)</th>
        <th>Est. RT Best Budget (Your Party)</th>
        <th>Cheaper Choice (Model Est.)</th>
      </tr>
    </thead>
    <tbody id="cpmCalcBody"></tbody>
  </table>
</section>

<h2>Complete Standardized Dataset (6 US Cruise Ports · Dec 2026)</h2>
<table>
  <thead>
    <tr>
      <th>Cruise Port &amp; Airport</th>
      <th>8-Day Official Parking</th>
      <th>Rideshare $/mi (Mid)</th>
      <th>Best 2-Pax Alt $/mi</th>
      <th>Park ÷ RS Ratio &amp; Verdict</th>
      <th>Official Source</th>
    </tr>
  </thead>
  <tbody>{''.join(table_rows)}</tbody>
</table>
<p><a class="cta" href="{esc(csv_href)}" download>Download Normalized CSV (us-cruise-parking-vs-airport-cost-per-mile-2027.csv)</a></p>

<h2>Methodology &amp; Normalization Caveats</h2>
<div class="card"><ul style="margin:4px 0 0">{caveat_items}</ul></div>

<h2>Embed &amp; Cite This Study (Free Under CC-BY 4.0)</h2>
<div class="card">
  <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px">
    <strong>HTML Embed Code (Chart 3 — The 30-Mile Break-Even Rule)</strong>
    <button type="button" class="copy-btn" id="copyCpmEmbedBtn">Copy Embed Code</button>
  </div>
  <p style="margin:0 0 8px;font-size:13px;color:var(--muted)">Journalists, cruise bloggers, and travel advisors may republish any chart or table with a visible attribution link to <span class="mono">{esc(url)}</span>.</p>
  <pre class="embed-pre" id="cpmEmbedPre">{esc(embed_snippet)}</pre>
</div>

<section class="firewall-box" aria-label="Optional Printable Port Exit Dossiers">
  <div><span class="badge tier-c">Independent &amp; Reader-Funded · Optional Printable PDFs</span></div>
  <h3 style="margin:6px 0 4px">Want All 6 Audited Port Dossiers + Group Cost-Split Worksheet Offline?</h3>
  <p style="margin:0;font-size:13px;color:#92400e">This study and CSV remain 100% free. Optional printable PDF dossiers ($9 single port / $19 6-port bundle / $49 travel advisor license) fund independent tariff audits with zero sponsored rankings.</p>
  <p style="margin:8px 0 0;display:flex;flex-wrap:wrap;gap:10px">
    <a class="cta" style="margin:0" href="{esc(site.get('payhip_urls', {}).get('us-6port-bundle', rel_url(base_path, 'dossiers')))}" target="_blank" rel="sponsored noopener noreferrer">Get 6-Port Bundle PDF on Payhip ($19) &nearr;</a>
    <a class="cta-sec" style="margin:0" href="{esc(rel_url(base_path, 'research', 'us-cruise-port-benchmark-2026'))}">Read Study #1: Seasonal Congestion Benchmark &rarr;</a>
  </p>
</section>

<h2>Frequently Asked Questions</h2>
{faqs_html}
{s2_alert_html}
<script>
(function(){{
  "use strict";
  var rows = {calc_rows_json};
  var nSel = document.getElementById("cpmNights");
  var pSel = document.getElementById("cpmPax");
  var tbody = document.getElementById("cpmCalcBody");
  var noteEl = document.getElementById("cpmCalcNote");
  function esc(s){{return String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");}}
  function renderCalc(){{
    var nights = parseInt(nSel.value, 10) || 7;
    var pax = parseInt(pSel.value, 10) || 2;
    var days = nights + 1;
    var xlMult = pax >= 4 ? 1.42 : 1.0;
    var cars = pax > 4 ? 2 : 1;
    noteEl.textContent = nights + " nights = " + days + " billable parking days · " + pax + " traveler" + (pax > 1 ? "s" : "");
    tbody.innerHTML = rows.map(function(r){{
      var park = r.daily * days;
      var rsRt = Math.round(r.rsOw * 2 * xlMult * cars);
      var budgetRt = r.isPerPerson ? Math.round((r.budgetOw2 / 2) * pax * 2) : Math.round(r.budgetOw2 * 2 * (pax > 4 ? 2 : 1));
      var best = Math.min(park, rsRt, budgetRt);
      var win = best === park
        ? '<span class="badge tier-a">Drive &amp; Park ($' + park + ')</span>'
        : (best === budgetRt
            ? '<span class="badge tier-b">Budget Alt ($' + budgetRt + ')</span>'
            : '<span class="badge tier-c">Rideshare ($' + rsRt + ')</span>');
      return '<tr>'
        + '<td><strong><a href="/ports/' + esc(r.slug) + '/">' + esc(r.name) + '</a></strong><br><small>' + esc(r.airport) + ' · ' + r.dist + ' mi</small></td>'
        + '<td><strong>$' + park + '</strong> <small>(' + days + 'd × $' + r.daily + ')</small></td>'
        + '<td>$' + rsRt + ' <small>($' + (rsRt / (r.dist * 2)).toFixed(2) + '/mi)</small></td>'
        + '<td>$' + budgetRt + ' <small>($' + (budgetRt / (r.dist * 2)).toFixed(2) + '/mi)</small></td>'
        + '<td>' + win + '</td>'
        + '</tr>';
    }}).join("");
  }}
  if(nSel && pSel && tbody){{
    nSel.addEventListener("change", renderCalc);
    pSel.addEventListener("change", renderCalc);
    renderCalc();
  }}
  var btn = document.getElementById("copyCpmEmbedBtn");
  var pre = document.getElementById("cpmEmbedPre");
  if(btn && pre){{
    btn.addEventListener("click", function(){{
      if(navigator.clipboard && navigator.clipboard.writeText){{
        navigator.clipboard.writeText(pre.textContent || "").then(function(){{
          btn.textContent = "Copied Embed HTML!";
          setTimeout(function(){{ btn.textContent = "Copy Embed Code"; }}, 1800);
        }});
      }}
    }});
  }}
}})();
</script>
"""

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": study["h1"],
                "description": study["meta_description"],
                "url": url,
                "datePublished": study["published_date"],
                "dateModified": study["published_date"],
                "image": [
                    abs_url(domain, base_path, "charts", "chart-4-airport-cost-per-mile-2027.png", trailing_slash=False),
                    abs_url(domain, base_path, "charts", "chart-5-8day-parking-vs-roundtrip-transfer-2027.png", trailing_slash=False),
                    abs_url(domain, base_path, "charts", "chart-6-parking-to-transfer-ratio-2027.png", trailing_slash=False),
                ],
                "author": {"@type": "Person", "name": "Kazutaka Kobayashi", "url": "https://webmaster-kazu.com/"},
                "publisher": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
            },
            {
                "@type": "Dataset",
                "name": "2027 US Cruise Port 8-Day Parking vs. Airport Cost-per-Mile Dataset",
                "description": study["meta_description"],
                "url": url,
                "dateModified": study["published_date"],
                "temporalCoverage": "2026/2027",
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "isAccessibleForFree": True,
                "creator": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
                "distribution": [
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": abs_url(domain, base_path, "data", "us-cruise-parking-vs-airport-cost-per-mile-2027.csv", trailing_slash=False)}
                ],
                "variableMeasured": [
                    "Standardized 8-Day Official Parking Cost (USD)",
                    "Airport Transfer Cost per Mile (USD/mile)",
                    "8-Day Parking to Round-Trip Rideshare Ratio"
                ]
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "Data Studies", "item": abs_url(domain, base_path, "research")},
                    {"@type": "ListItem", "position": 3, "name": "8-Day Parking vs. Airport Cost per Mile", "item": url},
                ]
            },
            {
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in study["faqs"]]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=study["seo_title"], desc=study["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body, og_image=abs_url(domain, base_path, "charts", "chart-6-parking-to-transfer-ratio-2027.png", trailing_slash=False), og_image_w=1632, og_image_h=832)


def export_conflicts_csv(dist_dir: Path, ledger: dict) -> None:
    out_dir = dist_dir / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "port", "conflict_type", "cruise_app_o1", "cruise_website_o2",
        "port_authority_or_aggregators_o4_o5", "cruiser_reports_o6",
        "binding_final_authority", "checked_date"
    ]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames)
    w.writeheader()
    for r in ledger["rows"]:
        w.writerow({
            "port": r["port"],
            "conflict_type": r["conflict_type"],
            "cruise_app_o1": r["o1_app"],
            "cruise_website_o2": r["o2_web"],
            "port_authority_or_aggregators_o4_o5": r["o4_port_o5_agg"],
            "cruiser_reports_o6": r["o6_rider"],
            "binding_final_authority": r["final_authority"],
            "checked_date": r["checked"],
        })
    (out_dir / "source-conflict-ledger-2027.csv").write_text(buf.getvalue(), encoding="utf-8")


def render_changes_2027_page(site: dict, base_path: str, hub: dict) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "changes", "2027")
    us_cards = "\n".join(
        f'<section class="card">{status_badge(it["status"])}'
        f'<h3><a href="{esc(rel_url(base_path, "ports", it["slug"]))}">{esc(it["port"])} &rarr;</a></h3>'
        f'<p style="margin:0;font-size:13.5px">{esc(it["summary"])}</p></section>'
        for it in hub["us_2027_changes"]
    )
    global_rows = "\n".join(
        f"<tr>"
        f"<td><strong>{esc(g['port'])}</strong><br><small>{esc(g['region'])}<br>{esc(g['mode'])}</small></td>"
        f"<td>{esc(g['what_changed'])}</td>"
        f"<td><span class=\"badge tier-{esc(g['tier'].lower())}\">Tier {esc(g['tier'])}</span><br>{esc(g['conflict_or_gap'])}<br><small>Checked: {esc(g['checked'])}</small></td>"
        f"</tr>"
        for g in hub["global_2027_watch"]
    )
    faqs = "".join(f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>' for f in hub["faqs"])
    c27_alert_html = render_email_alert_box("all_6", "/changes/2027/")
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; 2027 Cruise Port Changes</div>
<h1>{esc(hub['h1'])}</h1>
<div class="meta">
  <span class="badge tier-a">Checked {esc(site['updated_date'])}</span>
  <span class="badge tier-b">Next review: {esc(site.get('next_review_date', '2027-03-16'))}</span>
  Wave Season 2027 Tracker
</div>
<div class="answer-box"><strong>Why This 2027 Tracker Exists</strong>{esc(hub['quick_answer'])}</div>

<h2>US Homeport Changes Carrying Into 2027</h2>
<div class="grid">{us_cards}</div>

<h2>Global 2027 Port Rule &amp; Terminal Watchlist (5 High-Change Ports)</h2>
<p>Focused strictly on ports with confirmed 2027 rule shifts, new terminals, or unresolved source contradictions—never bloated into thin generic port lists:</p>
<table>
  <thead><tr><th style="width:20%">Port / Season / Mode</th><th style="width:42%">What Changed for 2027</th><th>Open Conflict / Dynamic Timing Note</th></tr></thead>
  <tbody>{global_rows}</tbody>
</table>

<p><small>Seeing conflicting times or pier numbers for your 2027 sailing? Check our <a href="{esc(rel_url(base_path, 'conflicts'))}" style="color:var(--accent);font-weight:700">Cruise Port Source Conflict Ledger &rarr;</a>.</small></p>

<h2>Frequently Asked Questions</h2>
{faqs}
{c27_alert_html}
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": hub["h1"],
                "description": hub["meta_description"],
                "url": url,
                "datePublished": site["updated_date"],
                "dateModified": site["updated_date"],
                "author": {"@type": "Organization", "name": site["name"]},
                "publisher": {"@type": "Organization", "name": site["name"]},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "2027 Port Changes", "item": url},
                ]
            },
            {
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in hub["faqs"]]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=hub["page_title"], desc=hub["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_conflicts_ledger_page(site: dict, base_path: str, ledger: dict) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "conflicts")
    csv_href = rel_url(base_path, "data", "source-conflict-ledger-2027.csv", trailing_slash=False)
    rows = "\n".join(
        f"<tr>"
        f"<td><strong>{esc(r['port'])}</strong><br><small>{esc(r['conflict_type'])}<br>Checked: {esc(r['checked'])}</small></td>"
        f"<td><strong>App:</strong> {esc(r['o1_app'])}<br><strong>Web:</strong> {esc(r['o2_web'])}</td>"
        f"<td>{esc(r['o4_port_o5_agg'])}</td>"
        f"<td>{esc(r['o6_rider'])}</td>"
        f"<td><span class=\"badge tier-d\">Tier D Conflict</span><br><strong>{esc(r['final_authority'])}</strong></td>"
        f"</tr>"
        for r in ledger["rows"]
    )
    tie_items = "".join(f"<li>{esc(x)}</li>" for x in ledger["tie_breaker_order"])
    faqs = "".join(f'<div class="faq-item"><h3>{esc(f["q"])}</h3><p>{esc(f["a"])}</p></div>' for f in ledger["faqs"])
    cf_alert_html = render_email_alert_box("all_6", "/conflicts/")
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; Source Conflict Ledger</div>
<h1>{esc(ledger['h1'])}</h1>
<div class="meta">
  <span class="badge tier-a">Checked {esc(site['updated_date'])}</span>
  <span class="badge tier-b">Neutral Source Comparison · Free CSV</span>
  <a href="{esc(csv_href)}" download style="color:var(--accent);font-weight:700">Download Conflict Ledger CSV &darr;</a>
</div>
<div class="answer-box"><strong>Why Sources Disagree (And Which One Wins)</strong>{esc(ledger['quick_answer'])}</div>
<div class="firewall-box">{esc(ledger['neutrality_rule'])}</div>

<h2>Source-by-Source Discrepancy Table (App vs. Web vs. Port vs. Onboard)</h2>
<table>
  <thead>
    <tr>
      <th style="width:16%">Port &amp; Conflict</th>
      <th style="width:22%">Cruise App (O1) &amp; Web (O2)</th>
      <th style="width:20%">Port Authority / Aggregators (O4–O5)</th>
      <th style="width:20%">Cruiser Reports (O6)</th>
      <th>Binding Tie-Breaker</th>
    </tr>
  </thead>
  <tbody>{rows}</tbody>
</table>
<p><a class="cta" href="{esc(csv_href)}" download>Download source-conflict-ledger-2027.csv</a></p>

<h2>Source Priority Order (When Schedules Conflict)</h2>
<div class="card"><ol style="margin:4px 0 0;padding-left:20px">{tie_items}</ol></div>

<h2>Frequently Asked Questions</h2>
{faqs}
{cf_alert_html}
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": ledger["h1"],
                "description": ledger["meta_description"],
                "url": url,
                "datePublished": site["updated_date"],
                "dateModified": site["updated_date"],
                "author": {"@type": "Organization", "name": site["name"]},
                "publisher": {"@type": "Organization", "name": site["name"]},
            },
            {
                "@type": "Dataset",
                "name": "Cruise Port Source Conflict Ledger (2027)",
                "description": ledger["meta_description"],
                "url": url,
                "dateModified": site["updated_date"],
                "temporalCoverage": "2026/2027",
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "isAccessibleForFree": True,
                "creator": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
                "distribution": [
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": abs_url(domain, base_path, "data", "source-conflict-ledger-2027.csv", trailing_slash=False)}
                ],
                "variableMeasured": ["Cruise App Value", "Website Value", "Port Authority Value", "Final Onboard Authority"]
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "Source Conflict Ledger", "item": url},
                ]
            },
            {
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in ledger["faqs"]]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=ledger["page_title"], desc=ledger["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_data_export_page(site: dict, base_path: str, de: dict, ports: list[dict]) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "data-export")
    csv_href = rel_url(base_path, "data", "curb-audit-cds-v1.csv", trailing_slash=False)
    json_href = rel_url(base_path, "data", "curb-audit-cds-v1.json", trailing_slash=False)
    uc_cards = "".join(
        f'<section class="card"><h3 style="margin-top:0">{esc(u["role"])}</h3><p style="margin:0;font-size:13.5px">{esc(u["use"])}</p></section>'
        for u in de.get("use_cases", [])
    )
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; Open Curb Data Export (CDS 1.1)</div>
<h1>{esc(de['h1'])}</h1>
<div class="meta"><span class="badge tier-a">Open Mobility Foundation CDS 1.1 Aligned</span> Updated {esc(site['updated_date'])} &middot; Next review: {esc(site.get('next_review_date', '2027-03-16'))}</div>
<div class="answer-box"><strong>Overview (Open Data &amp; B2B Inbound)</strong>{esc(de['quick_answer'])}</div>

<div class="grid">
  <section class="card">
    <h3>Curb Objects &amp; Port Tariffs (CSV)</h3>
    <p>{len(ports)} audited US cruise ports, terminal coordinates, daily &amp; 8-day parking math, Luggage Valet flags, official source URLs, and audit dates.</p>
    <a class="cta" href="{esc(csv_href)}" download>Download curb-audit-cds-v1.csv</a>
  </section>
  <section class="card">
    <h3>Structured Curb Audit Feed (JSON)</h3>
    <p>Machine-readable JSON bundle structured around CDS 1.1 Curb Objects &amp; Metrics fields for shuttle operators, travel agencies, and port researchers.</p>
    <a class="cta" href="{esc(json_href)}" download>Download curb-audit-cds-v1.json</a>
  </section>
  <section class="card">
    <h3>2026 6-Port Costs &amp; Congestion Benchmark (CSV)</h3>
    <p>Normalized 8-day parking math, FY25/CY25 movements per terminal-month, and moves per ship call (CC-BY 4.0 with attribution link).</p>
    <a class="cta" href="/data/us-cruise-ports-benchmark-2026.csv" download>Download us-cruise-ports-benchmark-2026.csv</a>
  </section>
  <section class="card">
    <h3>2027 8-Day Parking vs. Airport $/Mile Study (CSV)</h3>
    <p>Standardized 8-day official parking totals, one-way airport transfer $/mile, and 30-mile break-even ratios across 6 US ports (CC-BY 4.0).</p>
    <a class="cta" href="/data/us-cruise-parking-vs-airport-cost-per-mile-2027.csv" download>Download us-cruise-parking-vs-airport-cost-per-mile-2027.csv</a>
  </section>
  <section class="card">
    <h3>2027 Source Conflict Ledger (CSV)</h3>
    <p>Neutral side-by-side log of schedule &amp; pier conflicts across Cruise Apps, Websites, Port Authorities, and Aggregators.</p>
    <a class="cta" href="/data/source-conflict-ledger-2027.csv" download>Download source-conflict-ledger-2027.csv</a>
  </section>
</div>

<h2>Who Uses These Open Datasets? (3 Examples)</h2>
<div class="grid">{uc_cards}</div>

<div class="card" style="margin-top:16px;background:#f8fafc">
  <strong>Custom Port Data Feeds &amp; White-Label Briefs ($199/yr):</strong> Free CC-BY 4.0 datasets above remain permanently open. For scheduled quarterly feeds or co-branded agency handouts, contact <a href="https://webmaster-kazu.com/" target="_blank" rel="noopener noreferrer">webmaster-kazu.com &nearr;</a>.
</div>
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Dataset",
                "name": de["page_title"],
                "description": de["meta_description"],
                "url": url,
                "dateModified": site["updated_date"],
                "temporalCoverage": "2025/2027",
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "isAccessibleForFree": True,
                "creator": {"@type": "Organization", "name": site["name"], "url": abs_url(domain, base_path)},
                "variableMeasured": [
                    "Cruise Curb Zone Coordinates (CDS 1.1)",
                    "Standardized 8-Day Official Parking Cost (USD)",
                    "Airport Transfer Cost per Mile (USD/mile)",
                    "Schedule Source Conflict Status"
                ],
                "distribution": [
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": abs_url(domain, base_path, "data", "curb-audit-cds-v1.csv", trailing_slash=False)},
                    {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": abs_url(domain, base_path, "data", "curb-audit-cds-v1.json", trailing_slash=False)},
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": abs_url(domain, base_path, "data", "us-cruise-ports-benchmark-2026.csv", trailing_slash=False)},
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": abs_url(domain, base_path, "data", "us-cruise-parking-vs-airport-cost-per-mile-2027.csv", trailing_slash=False)},
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": abs_url(domain, base_path, "data", "source-conflict-ledger-2027.csv", trailing_slash=False)}
                ]
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "Open Data (CDS 1.1)", "item": url},
                ]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=de["page_title"], desc=de["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)

def render_methodology_page(site: dict, base_path: str, firewall: list[str], guardrails: list[str], seo_guardrails: list[str] | None = None) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "methodology")
    title = f"Methodology, Provenance Tiers & Firewall | {site['name']}"
    desc = "Transparent Tier A/B/C/D provenance standards, 3-timestamp P50/P90 wait stats (n>=5 guardrail), Editorial Firewall F1-F4 & Community Guardrails G1-G5."
    fw_items = "".join(f"<li>{esc(x)}</li>" for x in firewall)
    g_items = "".join(f"<li>{esc(x)}</li>" for x in guardrails)
    h_items = "".join(f"<li>{esc(x)}</li>" for x in (seo_guardrails or []))
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; Methodology &amp; Guardrails</div>
<h1>Methodology, Provenance Tiers &amp; Editorial Guardrails</h1>
<div class="meta"><span class="badge tier-a">Same Audit Standard as robotaxi.webmaster-kazu.com</span> Updated {esc(site['updated_date'])}</div>
<div class="answer-box"><strong>Core Principle</strong>{esc(site['methodology_note'])}</div>

<h2>1. Provenance Tiers (A / B / C / D)</h2>
<table>
  <thead><tr><th>Tier</th><th>Definition</th></tr></thead>
  <tbody>
    <tr><td><span class="badge tier-a">Tier A: Official</span></td><td>Verified directly on port authority tariffs, official Port Valet pages, or transit agencies (with https:// link &amp; audit date).</td></tr>
    <tr><td><span class="badge tier-b">Tier B: Cruiser-Reported</span></td><td>Live 3-timestamp disembarkation submissions (P50/P75/P90 once n&ge;5) and verified community reports.</td></tr>
    <tr><td><span class="badge tier-c">Tier C: Model Estimate</span></td><td>Calibrated rideshare, taxi, and shuttle ranges where operators use dynamic surge or lack public APIs.</td></tr>
    <tr><td><span class="badge tier-d">Tier D: Unverified / Gap</span></td><td>Unverified items (such as private WAV transfer rates without &ge;5 reports) or entries overdue for 30-day review.</td></tr>
  </tbody>
</table>

<h2>2. 3-Timestamp Honesty &amp; 2-Track KV Separation</h2>
<div class="card">
  <ul>
    <li><strong>Three Timestamps:</strong> We collect (1) walked off ship, (2) bags in hand, and (3) vehicle actually departed, alongside debarkation method (<span class="mono">self_assist</span> / <span class="mono">standard_tag</span> / <span class="mono">priority_suite</span> / <span class="mono">luggage_valet</span>).</li>
    <li><strong>Small-Sample Honesty:</strong> <span class="mono">n = 0</span> displays "No Live Data"; <span class="mono">1 &le; n &lt; 5</span> displays "Reference Only" with raw counts only (no % rates, no P75/P90); <span class="mono">n &ge; 5</span> enables P50/P75/P90.</li>
    <li><strong>2-Track Separation:</strong> Cruiser wait logs (<span class="mono">port:rider:&#123;port&#125;</span>) and facility/signage logs (<span class="mono">port:facility:&#123;port&#125;</span>) are never merged, and facility complaints are never shown as %.</li>
  </ul>
</div>

<h2>3. Editorial &amp; Monetization Firewall (F1 - F4)</h2>
<div class="firewall-box"><ol style="margin:4px 0 0;padding-left:20px">{fw_items}</ol></div>

<h2>4. Community &amp; Accessibility Guardrails (G1 - G5)</h2>
<div class="card"><ol style="margin:4px 0 0;padding-left:20px">{g_items}</ol></div>

<h2>5. Global SEO &amp; Source Neutrality Rules (H1 - H3)</h2>
<div class="card"><ol style="margin:4px 0 0;padding-left:20px">{h_items}</ol></div>
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": title, "description": desc, "url": url, "dateModified": site["updated_date"]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                {"@type": "ListItem", "position": 2, "name": "Methodology", "item": url},
            ]}
        ]
    }
    return render_shell(site=site, base_path=base_path, title=title, desc=desc, canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_about_page(site: dict, base_path: str, about: dict) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "about")
    dev = about["developer"]
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; About</div>
<h1>About Port Exit Atlas</h1>
<p>{esc(about['intro'])}</p>
<div class="card">
  <h2 style="margin-top:0;border:none;padding:0">Developer &amp; Sister Audit Project</h2>
  <p><strong>{esc(dev['name'])} ({esc(dev['handle'])})</strong> — {esc(dev['role'])}</p>
  <p>{esc(dev['bio'])}</p>
  <p>
    <a class="cta" style="margin-right:8px" href="{esc(dev['url'])}" target="_blank" rel="noopener noreferrer">webmaster-kazu.com &nearr;</a>
    <a class="cta" style="background:#0b2538" href="{esc(site['sister_site_url'])}" target="_blank" rel="noopener noreferrer">Sister Audit: {esc(site['sister_site_name'])} &nearr;</a>
  </p>
</div>
"""
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "AboutPage",
                "name": about["page_title"],
                "description": about["meta_description"],
                "url": url,
                "dateModified": site["updated_date"],
                "mainEntity": {"@id": f"{domain}/#author"},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url(domain, base_path)},
                    {"@type": "ListItem", "position": 2, "name": "About", "item": url},
                ]
            }
        ]
    }
    return render_shell(site=site, base_path=base_path, title=about["page_title"], desc=about["meta_description"], canonical=url, robots=ROBOTS_INDEX, json_ld=json_ld, body=body)


def render_404_page(site: dict, base_path: str, ports: list[dict]) -> str:
    domain = site["domain"].rstrip("/")
    url = abs_url(domain, base_path, "404.html", trailing_slash=False)
    title = f"Page Not Found (404) | {site['name']}"
    desc = "The requested cruise port page was not found. Browse our 6 audited US cruise homeports, 2027 rule tracker, or interactive same-day flight calculator."
    port_links = "".join(
        f'<li><a href="{esc(rel_url(base_path, "ports", p["slug"]))}">{esc(p["name"])}, {esc(p["state"])}</a> ({esc(p["airport_code"])})</li>'
        for p in ports
    )
    body = f"""
<div class="crumb"><a href="{esc(rel_url(base_path))}">Home</a> &rsaquo; 404 Not Found</div>
<h1>Page Not Found (404)</h1>
<div class="answer-box"><strong>Looking for a Cruise Port Guide?</strong>That URL does not exist or may have moved. Every audited US homeport lives at one permanent URL below.</div>
<div class="grid">
  <section class="card">
    <h2 style="margin-top:0;border:none;padding:0;font-size:18px">6 Audited US Cruise Ports</h2>
    <ul>{port_links}</ul>
  </section>
  <section class="card">
    <h2 style="margin-top:0;border:none;padding:0;font-size:18px">Popular 2027 Tools &amp; Studies</h2>
    <ul>
      <li><a href="{esc(rel_url(base_path))}">Same-Day Flight &amp; 8-Day Parking Calculator</a></li>
      <li><a href="{esc(rel_url(base_path, 'changes', '2027'))}">2027 Cruise Port Rule Changes Tracker</a></li>
      <li><a href="{esc(rel_url(base_path, 'conflicts'))}">Cruise Port Source Conflict Ledger</a></li>
      <li><a href="{esc(rel_url(base_path, 'research'))}">Open-Data Studies &amp; CC-BY CSVs</a></li>
      <li><a href="{esc(rel_url(base_path, 'luggage-valet'))}">6-Port Luggage Valet Audit</a></li>
    </ul>
  </section>
</div>
"""
    json_ld = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": url}
    return render_shell(site=site, base_path=base_path, title=title, desc=desc, canonical=abs_url(domain, base_path), robots=ROBOTS_NOINDEX, json_ld=json_ld, body=body)


def export_cds_files(dist_dir: Path, site: dict, ports: list[dict]) -> None:
    out_dir = dist_dir / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for p in ports:
        for mk in p["map_config"]["markers"]:
            records.append({
                "cds_version": "1.1-aligned",
                "curb_zone_id": f"{p['slug']}-{re.sub(r'[^a-z0-9]+', '-', mk['label'].lower()).strip('-')}",
                "port_slug": p["slug"],
                "port_name": p["name"],
                "state": p["state"],
                "object_type": mk["type"],
                "provenance_status": mk["status"],
                "label": mk["label"],
                "lat": mk["lat"],
                "lng": mk["lng"],
                "airport_code": p["airport_code"],
                "airport_distance_mi": p["airport_distance_mi"],
                "parking_daily_usd": p["parking_daily_usd"],
                "parking_7night_8day_usd": p["parking_daily_usd"] * 8,
                "luggage_valet_fit": p["suitability"]["luggage_valet"]["fit"],
                "walk_or_access_note": mk.get("walk_note", ""),
                "official_source_url": p["official_source_url"],
                "verified_date": p["verified_date"],
            })
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(records[0].keys()))
    writer.writeheader()
    writer.writerows(records)
    (out_dir / "curb-audit-cds-v1.csv").write_text(buf.getvalue(), encoding="utf-8")
    bundle = {
        "schema": "Open Mobility Foundation CDS 1.1 Aligned (Curb Objects & Audit Metrics)",
        "generated_by": site["name"],
        "updated_date": site["updated_date"],
        "record_count": len(records),
        "curb_objects": records,
    }
    (out_dir / "curb-audit-cds-v1.json").write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_sitemap_xml(site: dict, urls: list[str]) -> str:
    lastmod = site["updated_date"]
    domain = site["domain"].rstrip("/")
    entry_blocks = []
    for u in urls:
        path = u.replace(domain, "", 1) or "/"
        if path == "/":
            cf, prio = "weekly", "1.0"
        elif path.startswith("/ports/") or path in ("/ports/", "/changes/2027/", "/conflicts/"):
            cf, prio = "weekly", "0.9"
        elif path in ("/luggage-valet/", "/accessibility/") or path.startswith("/research/"):
            cf, prio = "monthly", "0.8"
        elif path in ("/for-travel-agents/", "/dossiers/"):
            cf, prio = "monthly", "0.7"
        elif path == "/data-export/":
            cf, prio = "monthly", "0.6"
        elif path == "/methodology/":
            cf, prio = "monthly", "0.5"
        else:
            cf, prio = "yearly", "0.4"
        entry_blocks.append(
            f"  <url>\n"
            f"    <loc>{esc(u)}</loc>\n"
            f"    <lastmod>{esc(lastmod)}</lastmod>\n"
            f"    <changefreq>{cf}</changefreq>\n"
            f"    <priority>{prio}</priority>\n"
            f"  </url>"
        )
    entries_xml = "\n".join(entry_blocks)
    xml_text = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries_xml}\n"
        "</urlset>\n"
    )
    root = ET.fromstring(xml_text)
    if not root.tag.endswith("urlset") or len(list(root)) != len(urls):
        raise ValueError("sitemap.xml failed XML validation")
    return xml_text


def build_robots_txt(domain: str) -> str:
    return f"""User-agent: *
Allow: /
Disallow: /api/

User-agent: OAI-SearchBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: Applebot-Extended
Allow: /

Sitemap: {domain}/sitemap.xml
"""


def build_llms_txt(data: dict, base_path: str, report: dict) -> str:
    site = data["site"]
    domain = site["domain"].rstrip("/")
    lines = [
        f"# {site['name']}",
        "",
        f"> Dated, sourced US cruise port disembarkation, same-day flight timing, 8-day parking math, Luggage Valet & accessibility audits. Audited {site['updated_date']}. Shares Tier A/B/C/D methodology with {site['sister_site_url']}.",
        "",
        "## Core Pages",
        f"- [Interactive Same-Day Flight & Port Exit Calculator]({abs_url(domain, base_path)})",
        f"- [6 US Cruise Ports Matrix (2027 Season)]({abs_url(domain, base_path, 'ports')})",
        f"- [2027 Cruise Port Changes Tracker]({abs_url(domain, base_path, 'changes', '2027')}): Wave Season 2027 rule & terminal updates (US + Santorini, Geiranger, Japan, Toronto, Grand Cayman).",
        f"- [Cruise Port Source Conflict Ledger]({abs_url(domain, base_path, 'conflicts')}): Neutral side-by-side comparison when Cruise App, Website, Port Authority & Aggregators disagree.",
        f"- [Luggage Valet Audit (Official vs. Reported vs. Contradictions)]({abs_url(domain, base_path, 'luggage-valet')})",
        f"- [Accessible Cruise Port Transfers & WAV Audit (P4 Neutral)]({abs_url(domain, base_path, 'accessibility')})",
        f"- [For Travel Advisors: Client-Ready Port Handouts (P5 B2B)]({abs_url(domain, base_path, 'for-travel-agents')})",
        f"- [Printable Port Exit Dossiers ($9 / $19 / $12 / $49 on Payhip)]({abs_url(domain, base_path, 'dossiers')})",
        f"- [US Cruise Port Open-Data Studies Hub]({abs_url(domain, base_path, 'research')})",
        f"- [2027 8-Day Parking vs. Airport Cost-per-Mile Study (3 Charts + Interactive Break-Even + CSV)]({abs_url(domain, base_path, 'research', 'parking-vs-airport-cost-per-mile-2027')}): Short-Hop Paradox ($9.38/mi FLL vs. $2.09/mi Galveston) & 30-Mile Drive-vs-Rideshare Break-Even Rule.",
        f"- [2026 US Cruise Port Costs & Congestion Benchmark (3 Charts + CSV)]({abs_url(domain, base_path, 'research', 'us-cruise-port-benchmark-2026')}): Standardized 8-day parking totals & normalized seasonal terminal congestion across 6 major US ports.",
        f"- [Open Curb Data Export (CDS 1.1 CSV / JSON)]({abs_url(domain, base_path, 'data-export')})",
        f"- [Methodology, Firewall F1-F4 & Guardrails G1-G5]({abs_url(domain, base_path, 'methodology')})",
        f"- [About & Developer]({abs_url(domain, base_path, 'about')})",
        "",
        "## Audited US Cruise Ports",
    ]
    for p in data["ports"]:
        if report["ports"][p["slug"]]["passed"]:
            lines.append(f"- [{p['name']}, {p['state']}]({abs_url(domain, base_path, 'ports', p['slug'])}): {p['quick_answer']}")
    return "\n".join(lines) + "\n"


def build_cf_headers() -> str:
    return """/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: SAMEORIGIN
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=(self)
  Cache-Control: public, max-age=300, s-maxage=3600

/api/*
  Cache-Control: no-store

/charts/*
  Cache-Control: public, max-age=86400, s-maxage=604800

/data/*
  Cache-Control: public, max-age=3600, s-maxage=86400

/og-port-exit-atlas-2027.png
  Cache-Control: public, max-age=86400, s-maxage=604800

/favicon.svg
  Cache-Control: public, max-age=604800, s-maxage=2592000

/favicon-48.png
  Cache-Control: public, max-age=604800, s-maxage=2592000

/apple-touch-icon.png
  Cache-Control: public, max-age=604800, s-maxage=2592000

/sitemap.xml
  Content-Type: application/xml; charset=utf-8
  Cache-Control: public, max-age=3600

/llms.txt
  Content-Type: text/markdown; charset=utf-8
  Cache-Control: public, max-age=3600
"""


def main() -> None:
    strict = "--strict" in sys.argv
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    site = data["site"]
    domain = site["domain"].rstrip("/")
    base_path = site.get("base_path", "").strip("/")
    base_path = f"/{base_path}" if base_path else ""
    products_by_id = {p["id"]: p for p in data["dossiers"]["products"]}

    report = evaluate_ports_quality(data["ports"])
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    if ROOT_INDEX_SRC.exists():
        shutil.copy2(ROOT_INDEX_SRC, DIST_DIR / "index.html")
    else:
        raise FileNotFoundError("Missing index.html in project root")

    urls = [
        abs_url(domain, base_path),
        abs_url(domain, base_path, "ports"),
        abs_url(domain, base_path, "luggage-valet"),
        abs_url(domain, base_path, "accessibility"),
        abs_url(domain, base_path, "for-travel-agents"),
        abs_url(domain, base_path, "dossiers"),
        abs_url(domain, base_path, "data-export"),
        abs_url(domain, base_path, "methodology"),
        abs_url(domain, base_path, "about"),
    ]
    failed = []

    for folder, html_out in [
        ("ports", render_ports_hub(site, base_path, data["ports"], report, tariff_log=data.get("tariff_change_log"))),
        ("luggage-valet", render_luggage_valet_page(site, base_path, data["luggage_valet_guide"])),
        ("accessibility", render_accessibility_page(site, base_path, data["accessibility_page"])),
        ("for-travel-agents", render_travel_agents_page(site, base_path, data["travel_agents_page"])),
        ("dossiers", render_dossiers_page(site, base_path, data["dossiers"])),
        ("data-export", render_data_export_page(site, base_path, data["data_export_page"], data["ports"])),
        ("methodology", render_methodology_page(site, base_path, data["editorial_firewall"], data["community_guardrails"], seo_guardrails=data.get("global_seo_guardrails"))),
        ("about", render_about_page(site, base_path, data["about"])),
    ]:
        (DIST_DIR / folder).mkdir(parents=True, exist_ok=True)
        (DIST_DIR / folder / "index.html").write_text(html_out, encoding="utf-8")

    # Emit Teaser Preview HTML (noindex + canonical; NEVER full paid text or print giveaway!)
    for dp in data["ports"]:
        (DIST_DIR / "dossiers" / f"{dp['slug']}-dossier-2026-12.html").write_text(
            render_dossier_teaser_preview(site, dp, products_by_id), encoding="utf-8"
        )

    for p in data["ports"]:
        slug = p["slug"]
        passed = report["ports"][slug]["passed"]
        if passed:
            urls.append(abs_url(domain, base_path, "ports", slug))
        else:
            failed.append((f"/ports/{slug}/", report["ports"][slug]["reasons"]))
        others = [x for x in data["ports"] if x["slug"] != slug and report["ports"][x["slug"]]["passed"]]
        pdir = DIST_DIR / "ports" / slug
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "index.html").write_text(
            render_port_page(site, base_path, p, data["suitability_scenarios"], products_by_id, others, passed),
            encoding="utf-8",
        )

    # Copy root static brand assets (favicon.svg, favicon-48.png, apple-touch-icon.png, og-*.png) -> dist/
    static_root = BASE_DIR / "static"
    if static_root.exists():
        for asset in static_root.iterdir():
            if asset.is_file():
                shutil.copy2(asset, DIST_DIR / asset.name)

    # Copy static/charts/* -> dist/charts/*
    charts_src = static_root / "charts"
    if charts_src.exists():
        charts_dst = DIST_DIR / "charts"
        charts_dst.mkdir(parents=True, exist_ok=True)
        for img in charts_src.glob("*.png"):
            shutil.copy2(img, charts_dst / img.name)

    # Emit custom 404.html (noindex, helpful recovery links)
    (DIST_DIR / "404.html").write_text(
        render_404_page(site, base_path, data["ports"]), encoding="utf-8"
    )

    if "research_study" in data and "parking_vs_airport_study" in data:
        (DIST_DIR / "research").mkdir(parents=True, exist_ok=True)
        (DIST_DIR / "research" / "index.html").write_text(
            render_research_hub_page(site, base_path, data["research_study"], data["parking_vs_airport_study"]),
            encoding="utf-8",
        )
        urls.append(abs_url(domain, base_path, "research"))

    if "research_study" in data:
        rs = data["research_study"]
        rdir = DIST_DIR / "research" / rs["slug"]
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "index.html").write_text(
            render_research_study_page(site, base_path, rs), encoding="utf-8"
        )
        export_benchmark_csv(DIST_DIR, rs)
        urls.append(abs_url(domain, base_path, "research", rs["slug"]))

    if "parking_vs_airport_study" in data:
        ps2 = data["parking_vs_airport_study"]
        p2dir = DIST_DIR / "research" / ps2["slug"]
        p2dir.mkdir(parents=True, exist_ok=True)
        (p2dir / "index.html").write_text(
            render_cost_per_mile_study_page(site, base_path, ps2), encoding="utf-8"
        )
        export_cost_per_mile_csv(DIST_DIR, ps2)
        urls.append(abs_url(domain, base_path, "research", ps2["slug"]))

    if "changes_2027_hub" in data:
        c27_dir = DIST_DIR / "changes" / "2027"
        c27_dir.mkdir(parents=True, exist_ok=True)
        (c27_dir / "index.html").write_text(
            render_changes_2027_page(site, base_path, data["changes_2027_hub"]), encoding="utf-8"
        )
        urls.append(abs_url(domain, base_path, "changes", "2027"))

    if "conflicts_ledger" in data:
        cf_dir = DIST_DIR / "conflicts"
        cf_dir.mkdir(parents=True, exist_ok=True)
        (cf_dir / "index.html").write_text(
            render_conflicts_ledger_page(site, base_path, data["conflicts_ledger"]), encoding="utf-8"
        )
        export_conflicts_csv(DIST_DIR, data["conflicts_ledger"])
        urls.append(abs_url(domain, base_path, "conflicts"))

    export_cds_files(DIST_DIR, site, data["ports"])
    (DIST_DIR / "sitemap.xml").write_text(build_sitemap_xml(site, urls), encoding="utf-8")
    (DIST_DIR / "robots.txt").write_text(build_robots_txt(domain), encoding="utf-8")
    (DIST_DIR / "llms.txt").write_text(build_llms_txt(data, base_path, report), encoding="utf-8")
    (DIST_DIR / "_headers").write_text(build_cf_headers(), encoding="utf-8")

    forbidden_hits = audit_forbidden_copy(DIST_DIR)
    dataset_violations = audit_dataset_jsonld(DIST_DIR)
    preview_leaks = audit_preview_leak(DIST_DIR)
    link_violations = audit_outbound_and_internal_links(DIST_DIR)
    onpage_cwv_violations = audit_onpage_seo_and_cwv(DIST_DIR)

    report["forbidden_copy_hits"] = forbidden_hits
    report["dataset_jsonld_violations"] = dataset_violations
    report["preview_leak_violations"] = preview_leaks
    report["link_hygiene_violations"] = link_violations
    report["onpage_seo_cwv_violations"] = onpage_cwv_violations
    (DIST_DIR / "quality_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Built Port Exit Atlas into: {DIST_DIR}")
    print(f"Pages built -> Ports: {len(data['ports'])}, Core/Research/Trackers: 13, Teaser Previews: 6, Custom 404: 1, Open Data Files: 5")
    print(f"Indexable URLs in sitemap.xml: {len(urls)}")
    print(f"Guardrail G4 / internal code violations: {len(forbidden_hits)}")
    print(f"Dataset JSON-LD violations (creator/license/schema): {len(dataset_violations)}")
    print(f"Paid-PDF preview leak violations: {len(preview_leaks)}")
    print(f"Link hygiene violations (broken / invisible Unicode / trailing dot): {len(link_violations)}")
    print(f"On-page SEO & CWV violations (title/meta/og:image/favicon/CLS): {len(onpage_cwv_violations)}")

    if forbidden_hits or dataset_violations or preview_leaks or link_violations or onpage_cwv_violations:
        for h in forbidden_hits:
            print(f"  - COPY VIOLATION: {h}")
        for v in dataset_violations:
            print(f"  - DATASET JSON-LD VIOLATION: {v}")
        for l in preview_leaks:
            print(f"  - PREVIEW LEAK VIOLATION: {l}")
        for lv in link_violations:
            print(f"  - LINK HYGIENE VIOLATION: {lv}")
        for ov in onpage_cwv_violations:
            print(f"  - ON-PAGE SEO / CWV VIOLATION: {ov}")
        if strict:
            sys.exit(1)

    if failed:
        print("QUALITY GATE FAILURES:")
        for path, reasons in failed:
            print(f"  - {path}: {', '.join(reasons)}")
        if strict:
            sys.exit(1)
    else:
        print("All pages PASSED Anti-Doorway, XML, Guardrail G4 & Provenance Quality Gates.")


if __name__ == "__main__":
    main()
