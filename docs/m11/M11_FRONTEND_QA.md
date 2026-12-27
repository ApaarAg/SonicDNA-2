# M11 Frontend & Browser QA Report

**Repository:** `https://github.com/ApaarAg/SonicDNA-2`  
**Inspected Files:** `frontend/index.html`, `frontend/login.html`  
**Live Browser Tooling:** Headless Google Chrome (`1440x900`, `1024x768`, `768x1024`, `390x844`, `360x800`) via Playwright.

---

## 1. Static Syntax & Contract Verification
- Extracted and verified **22/22** inline `<script>` blocks in `frontend/index.html` and **2/2** inline `<script>` blocks in `frontend/login.html` via `node --check` (`0` syntax errors).
- Verified accessibility and DOM structure in `backend/test_m11_frontend_contracts.py` (`6/6` tests passing):
  - All `<button>` elements define explicit `type` attributes.
  - All interactive inputs, selects, ranges, and checkboxes expose `aria-label` or `<label for=...>`.
  - `#scene-8` Atlas map markers expose `tabindex="0"`, `role="button"`, `aria-label`, and Enter/Space keyboard handlers.
  - Unified `normalizeGenomeFeatures` and `normalizeGenome` scale mapping executed directly in Node.js with identical normalized outputs.

---

## 2. Frontend Defects Identified & Fixed in M11
1. **Listener Validation Payload & Summary Key Mismatches (P0/P1):** Aligned `/validation/enroll`, `/validation/rate-comparison`, `/validation/rate-slate`, `/validation/summary`, and `/validation/info` request payloads and rendered summary counters (`participant_count`, `comparison_rating_count`, `rating_count`, `assessment_completed_count`) with `backend/listener_validation.py`.
2. **Scene 7 `.display` Selector Overwrite (P1):** Replaced broad `querySelectorAll('#scene-7 .display')` mutations with explicit spans (`#social-stat-users`, `#social-stat-clusters`, `#social-stat-similarity`), preserving `"Some people were always listening to the same universe."`.
3. **Anonymous `user_id` 401 Trap (P1):** Removed `sonicState.user_id || 'anonymous'` fallback; enforced `ensureSessionToken()` hydration before fetching `/recommendations/generate`.
4. **DOM / SVG XSS & Selector Injection (P1):** Escaped Atlas SVG `innerHTML` city labels (`esc(...)`), wrapped dynamic country/region CSS attribute queries with `CSS.escape(...)`, and URL-encoded `shareCode` via `encodeURIComponent(...)`.
5. **Account Delete Field Mismatch Caught by Playwright (P0):** Live browser verification caught `HTTP 400: "confirm_password is required to delete a password-protected account."` because `frontend/index.html` sent `{ password }` instead of `{ confirm_password: password }`. Fixed and verified live (`200`).
6. **NL Track "+ Add to Playlist" Eligibility Rejection Caught by Playwright (P1):** Clicking `.rec-add-pl-btn` on any NL recommendation card previously returned `HTTP 400` because `RecommendationService` attached legacy `"spotify_uri": "sonicdna:track:..."`. Fixed in `backend/playlist_generator.py` and verified live (`200`).
7. **Responsive Layout, Persistent Mini-Player, & A11y Fixes (P1/P2):** Added responsive mobile navigation drawer (`#btn-mobile-nav`, `#mobile-nav-drawer`), constrained header width below `390px`, prevented mobile clipping on Atlas legend and share/shift cards, preserved mini-player audio across `#scene-*` anchor navigation (`stopClipAudio()` instead of killing mini-player), added `#account-modal` export & deletion UI, and added footer clearance when `#sonic-mini-player` is open.

---

## 3. Live 5-Viewport Chrome QA Results

| Viewport | `innerWidth` | `scrollWidth` | Horizontal Overflow | Header Height | Nav Bar / Mobile Drawer | Result |
|---|---:|---:|---|---:|---|---|
| `1440x900` | 1440 | 1440 | `false` | 62px | Desktop nav visible | PASS |
| `1024x768` | 1024 | 1024 | `false` | 62px | Desktop nav visible | PASS |
| `768x1024` | 768 | 768 | `false` | 58px | Mobile drawer toggled `true` | PASS |
| `390x844` | 390 | 390 | `false` | 52px | Mobile drawer toggled `true` | PASS |
| `360x800` | 360 | 360 | `false` | 52px | Compact header (`accountRight=310 <= 360`) | PASS |

---

## 4. Live Browser E2E Flow Verification
Executed against `http://127.0.0.1:8000` in headless Chrome (`console_errors: []`, `page_errors: []`, `http_errors: []`):
1. **Registration & Redirect (`login.html` -> `index.html`):** HTTP `200`, header pill displays registered user name + `SIGN OUT`.
2. **Scene 7 Headline Integrity:** Preserved `"Some people were always listening to the same universe."`.
3. **Onboarding & Adaptive Quiz (`#scene-quiz`):** Bypassed optional Spotify -> selected region -> started adaptive assessment -> rated pairs/questions (6 interactions); telemetry updated live (`"Comparisons: 3 · Adaptive range: 8–30 · Confidence: 34% · Est. 6–17 left"`).
4. **NL Discovery + Playlist Track Addition + Mini-Player:** `/recommendations/nl` returned `200` (`12` real verified catalog cards rendered); `.rec-add-pl-btn` returned `200` (`My SonicDNA Mix` persisted); `.rec-play-btn` opened `#sonic-mini-player` and remained open when navigating to `#scene-6`.
5. **Prompt Playlist & Reload Persistence:** `/playlists/generate-from-prompt` returned `200` (`10` real tracks rendered in `#pl-tracks`); after `page.reload()`, session pill and user playlists remained intact.
6. **Listener Validation Study E2E:** Rendered 4 privacy rules -> enrolled anonymous participant (`200`) -> rated pair comparison (`200`) -> rated slate (`200`) -> deleted participant (`200`).
7. **Account Export & Deletion (`#account-modal`):** `GET /auth/export` (`200`), `DELETE /auth/me` with `confirm_password` (`200`), header reset to `Guest / SIGN IN`.
