# M11.1 Atlas Hover & User-Location Glitch Root-Cause & Fix

**File Modified:** `frontend/index.html` (`#scene-8`, `.city-node` CSS & SVG marker renderer)

---

## 1. Exact Reproduction Before Fix (Headless Chrome)
Hovering the center of the first `.city-node` marker on `http://127.0.0.1:8000/` produced:
- Marker bounding-box shift: **`dx = -19.88px`, `dy = +9.78px`**, launching the marker away from the pointer.
- Tooltip state after `450ms`: **`opacity = "0"`** (marker escaped under cursor, triggering `mouseleave` immediately).

---

## 2. Root Causes
1. **Missing `transform-box: fill-box` on SVG `.city-node`:** `.city-node:hover { transform: scale(...) }` defaulted to `transform-box: view-box`, scaling each city group around the SVG canvas center `(422.8, 470.9)` rather than the marker's own center.
2. **Animated Ripple Intercepting Pointer Events:** The pulsing `<circle><animate attributeName="r" from="3" to="14" .../></circle>` lacked `pointer-events="none"`, causing the hit target bounding box to oscillate continuously.
3. **Unclamped Tooltip Coordinates:** `tooltip.style.left` / `top` had no container bounds clamping near right/bottom edges.

---

## 3. Implemented Fixes & Post-Fix Chrome Verification
- Added `transform-box: fill-box; transform-origin: center;` on `.city-node`.
- Added `pointer-events="none"` on the animated ripple `<circle>` and added a steady transparent hit-target `<circle r="10" fill="transparent" />` inside `.city-node`.
- Clamped `#atlas-tooltip` `left` / `top` coordinates within the Atlas container bounds and reset tooltip cleanly on `mouseleave` and click.
- **Post-Fix Chrome Verification (`m11_1_browser_qa.py`):**
  - `tooltip_opacity_on_hover`: **`"1"`** (tooltip stays visible cleanly)
  - `tooltip_inside_container`: **`true`**
  - `tooltip_opacity_on_leave`: **`"0"`**
  - Visual screenshot (`m11_1_atlas_hover_1440.png`) confirms the New York City tooltip renders crisply beside the marker inside the Atlas frame with zero flicker or overflow.
