# M11.1 Sonic Genome Section (`#scene-3`) UX & Responsive Audit

**File Modified:** `frontend/index.html`, `backend/test_m11_1_frontend_contracts.py`

---

## 1. Root Causes Identified & Remediated
1. **Missing Vertical Flex Column (`flex-col`):** `#scene-3` previously used `flex items-center` without `flex-col`, causing `#sonic-16d-panel` (when unhidden after calibration) to sit side-by-side horizontally beside the 7-strand + Helix block and crush/clip both columns. Changed `#scene-3` to `flex flex-col justify-center py-20 md:py-28`.
2. **Uncalibrated Empty State:** Added `#sonic-16d-empty` inside `#sonic-16d-panel` so pre-calibration visitors see a clean guidance card rather than an abruptly missing section.
3. **Score, Confidence & Uncertainty Consistency:** Every 16D card in `#dims-16d-grid` renders a consistent `0–100%` score, explicit `Conf: X%`, uncertainty interval (`±Y% (lo–hi%)`), low/high pole labels, honest evidence summary, and inline adjustment slider (`/profile/correct`).

---

## 2. Live Chrome 5-Viewport Verification (`m11_1_browser_qa.py`)

| Viewport | `scrollWidth <= innerWidth` | `flexDirection` | `panelVisible` | `dimCardsCount` | `helix_panel_overlap` | `stacked_vertically` |
|---|---|---|---|---:|---|---|
| `1440x900` | PASS (`1440`) | `column` | `true` | `16` | `false` | `true` |
| `1024x768` | PASS (`1024`) | `column` | `true` | `16` | `false` | `true` |
| `768x1024` | PASS (`768`) | `column` | `true` | `16` | `false` | `true` |
| `390x844` | PASS (`390`) | `column` | `true` | `16` | `false` | `true` |
| `360x800` | PASS (`360`) | `column` | `true` | `16` | `false` | `true` |
