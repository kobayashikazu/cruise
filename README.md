# Port Exit Atlas (`cruise.webmaster-kazu.com`) — US Cruise Port Disembarkation, Same-Day Flight & Parking Audit

Rebuilt MVP repository incorporating the **2026-12-16 Deep-Dive Audit**:
- **T0 Fastest-Dollar Monetization:** Direct reader-funded PDF Dossiers on **Payhip** ($9 single port / $19 6-port bundle / $12 P4 Accessible Worksheet / $49-$99 P5 Travel Advisor License) — zero approval wait, instant Stripe/PayPal payout, $0 minimum threshold. (Go Port 10% requires CLIA/IATA + W-9 agent portal booking and is deferred to T2.)
- **Core Need Centered:** Same-day flight back-calculation & the 3 disembarkation clocks (Self-Assist 6:30-7:00 AM / Standard Tags / Suite Priority) + accurate N+1 day garage billing (Port Canaveral `$20/day + tax` = 8 days `$160+`; PortMiami Oct 2026 hike `$28-$35/day`, no debit cards, lost ticket max `$275`).
- **High-Value Target Pages:** `/accessibility/` (P4 neutral audit per Guardrail G2), `/for-travel-agents/` (P5 B2B client handouts), `/dossiers/` (Payhip storefront hub), plus a print-ready `dist/dossiers/port-canaveral-dossier-2026-12.html` you can save directly as PDF for Payhip.
- **Strict Community Guardrails (G1-G5):** Cruise Critic is **OBSERVATION ONLY** (zero posting, zero URLs, zero Roll Call participation). Community answers go to **Reddit** (`r/Cruise`, `r/royalcaribbean`, `r/Carnival`, `r/DisneyCruise`, local city subs) and **TripAdvisor** (with disclosure).

## Repository Layout

- `data/ports_data.json` — 6 audited US homeports, 8-day parking math, Luggage Valet contradictions (G3), P4 Accessibility matrix, P5 Travel Advisor page, and T0 Payhip Dossier catalog.
- `build_ssg.py` — Zero-dependency Python 3 SSG + Anti-Doorway, XML (`ElementTree`), and Guardrail G4 (anti-fear-mongering) quality gates + CDS 1.1 CSV/JSON exporter + printable Port Canaveral PDF HTML generator.
- `index.html` — Same-Day Flight reverse calculator, 3-clock selector, N+1 day parking calculator, Leaflet map, 3-timestamp KV form, and Firewall-separated Payhip cards.
- `functions/api/reports.js` — Cloudflare Pages Function (`PORT_REPORTS_KV`) storing 3-timestamp cruiser logs (`port:rider:{port}`) and facility/WAV/valet friction logs (`port:facility:{port}`).

## Build & Verify

```bash
python3 build_ssg.py --strict
```

Output lands in `dist/` (15 indexable URLs in `sitemap.xml` + `dist/dossiers/port-canaveral-dossier-2026-12.html` + CDS 1.1 CSV/JSON).

## First 7-Day Launch Checklist (T0 Fastest Dollar)

1. **Day 1 (Done):** Domain is configured to **`https://cruise.webmaster-kazu.com`** and all 4 live Payhip URLs are wired (`dHWSc` $9, `MS0oX` $19, `z1HdM` $12, `3sQ5q` $49).
2. **Day 2:** Create a **new, separate Cloudflare Pages project** (leaving `robotaxi.webmaster-kazu.com` untouched), set Build command `python3 build_ssg.py --strict` and Output directory `dist`, attach Custom Domain **`cruise.webmaster-kazu.com`**, and bind a new KV namespace (e.g. `port-exit-reports`) as **`PORT_REPORTS_KV`** in **Settings -> Functions -> KV namespace bindings**, then redeploy.
3. **Day 3:** All 6 ports now build print-ready PDF sheets in `dist/dossiers/<port>-dossier-2026-12.html` (start with `port-canaveral-dossier-2026-12.html` and `portmiami-dossier-2026-12.html`). Open in Chrome -> **Print -> Save as PDF**, upload to Payhip at **$9** (single port) / **$19** (6-port bundle), and test with a 100% discount code.
4. **Day 4-5:** Answer active Port Canaveral / PortMiami / Seattle questions on **Reddit** (`r/royalcaribbean`, `r/Cruise`) and **TripAdvisor** using complete self-contained answers + `Checked YYYY-MM-DD` + operator disclosure. **Do NOT post on Cruise Critic or Roll Calls (G1).**
5. **Day 6-7:** Collect 3-timestamp reports (`walked_off_time`, `bags_in_hand_time`, `vehicle_departed_time`), roll live observations into v1.1 PDF updates, and add the $19 6-Port Bundle & $12 Accessible Worksheet on Payhip. Hold Go Port / Amazon / Booking applications until traffic matures (T2).

## Reddit Self-Contained Reply Templates (English · With Disclosure)

### Template A — Port Canaveral Parking & ADA Waiver (P1/P4)
> Short answer for Port Canaveral: the port's own lot is $20/day plus tax, charged for both arrival and departure day, so a 7-night sailing is 8 days = $160 + tax. Card only, no cash, no reservations, gates open 10 AM. Disability fee waivers exist but only for adapted vehicles with a lift/ramp, a Florida Toll Exemption Permit, or a Florida DV plate—a regular placard alone is not listed as qualifying. Please confirm with the port before relying on it. Checked 2026-12-16.
> Disclosure: I maintain an independent, unaffiliated port audit; the numbers above are the whole answer, no need to click anything.

### Template B — Same-Day Flight & Three Clocks (P1/P2)
> Three separate clocks on disembarkation morning, and mixing them up is what makes flights tight:
> - Self-assist (carry every bag yourself) usually starts ~6:30-7:00 AM.
> - Numbered luggage tags: you collect bags in a numbered row after customs.
> - Luggage Valet, where offered (Seattle free Port Valet >=11:00 AM; Port Everglades paid ~$29/pp >=11:20 AM on participating airlines).
> A shared shuttle may wait until it is full, so it is not a fixed departure time. Checked 2026-12-16; verify inside your cruise app.

### Template C — 3-Timestamp Data Call (No Links, No Solicitation)
> If you sailed out of Port Canaveral this month, could you drop three timestamps: (1) when you walked off, (2) when you had your bags, (3) when your shuttle/car actually left? I'm aggregating the spread by departure method because the app only shows one assigned time. Happy to post the summary back in this thread next week. No links, no sign-ups.

## Open-Data Studies Included (Linkable Assets · CC-BY 4.0)

- `/research/` — Hub page for all original US cruise port data studies.
- `/research/parking-vs-airport-cost-per-mile-2027/` — Standardized 7-night (8-day) parking vs. airport transfer cost per mile ($/mi), 30-mile break-even rule, 3 high-res charts (`chart-4` to `chart-6`), interactive N+1 day break-even tester, and downloadable CSV.
- `/research/us-cruise-port-benchmark-2026/` — Volume, normalized seasonal congestion per terminal-month, and 8-day parking benchmark (`chart-1` to `chart-3` + CSV).
- `/changes/2027/` & `/conflicts/` — Wave Season 2027 rule tracker and neutral Source Conflict Ledger (CSV).

## v5 Monetization & Email Capture Fixes (2026-12-16)

- **Teaser Preview Fix (`audit_preview_leak`):** Public `/dossiers/<port>-dossier-2026-12.html` pages now show a TOC + Chapter 1 excerpt + locked Chapter 7 preview + Free-vs-Paid clarity table (zero full-text or Print-to-PDF giveaway).
- **Value Ladder Re-Order:** `$19` US 6-Port Bundle (Best Value) and `$49` Travel Advisor B2B License lead the lineup, with `$9` Port Canaveral positioned cleanly as a single-port entry option.
- **2027 Tariff Change Email Alert (`/api/subscribe`):** Reuses the existing `PORT_REPORTS_KV` binding under key `alerts:subscribers` (separating `cruiser` vs `travel_advisor` leads). To export subscribers:
  ```bash
  npx wrangler kv key get "alerts:subscribers" --namespace-id=<YOUR_KV_ID> --remote --text > subscribers.json
  ```
- **Optional Automated Welcome Email (Resend):** Add secret `RESEND_API_KEY` (and optional `ALERT_FROM_EMAIL`) in Cloudflare Pages -> Settings -> Environment Variables to automatically send a 2027 Tariff Summary + Dossier/Advisor welcome email upon signup.
