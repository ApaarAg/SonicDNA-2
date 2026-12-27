# M11 Listener Validation Study Protocol (Participant-Ready)

**Module:** `backend/listener_validation.py`  
**Frontend Surface:** `#scene-listener-study` (`frontend/index.html`)  
**Study Status:** **Participant-Ready Infrastructure Verified; Live Human Recruitment Pending** (`0` synthetic participants represented as human data).

---

## 1. Informed Consent & Privacy Architecture
All participants interact under explicit opt-in consent and data-minimization safeguards rendered dynamically from `/validation/info`:
- Explicit checkbox consent (`consent_accepted`) required before enrollment (`400` if omitted).
- **Zero PII Collection:** Only an anonymous opaque `participant_id` plus hashed `participant_seed` are stored (no name, email, or IP required by `/validation/*`).
- **Production Authorization Guards:** Under `SONICDNA_ENV=production`, `POST /validation/rate-comparison` and `POST /validation/assessment-complete` enforce `_authorize_validation_write()` (requiring verified `participant_seed` ownership matching `participant_id`, or `X-Admin-Token`), and `GET /validation/participants` requires `X-Admin-Token`, while `/validation/enroll` and `/validation/rate-slate` remain anonymous seed-derived study endpoints.
- **Right to Withdraw / Delete:** `DELETE /validation/participant/{participant_id}` (tested both via API and Playwright `#btn-val-delete`) permanently purges participant enrollment, comparison ratings, and slate ratings (`200`).

---

## 2. Measurement Endpoints & Collected Metrics
1. **Onboarding & Assessment Calibration Comparison (`POST /validation/rate-comparison`):** Collects pair clarity, perceived contrast along intended dimension, replay counts, and confidence feedback on real-music comparisons.
2. **Recommendation Slate Satisfaction (`POST /validation/rate-slate`):** Captures 1–5 ratings for recommendation relevance, novelty/discovery satisfaction, playlist coherence, perceived diversity, playback failures, and mismatch notes (including blinded A/B strategy tags where configured).
3. **Summary Telemetry (`GET /validation/summary`):** Exposes aggregate anonymous counts (`participant_count`, `comparison_rating_count`, `rating_count`, `assessment_completed_count`, and aggregate ratings) without exposing individual seeds.

---

## 3. Target Study Protocol (10–20 Voluntary Participants)
- **Step 1:** Review privacy guarantees & opt in via `#scene-listener-study`.
- **Step 2:** Complete the adaptive real-audio listening assessment (`8–30` comparisons depending on confidence stopping).
- **Step 3:** Evaluate 2+ recommendation modes and prompt-generated playlists, playing actual Creative Commons audio and reporting any playback stalls.
- **Step 4:** Submit comparison & slate ratings (`POST /validation/rate-comparison`, `POST /validation/rate-slate`), optionally export or withdraw/delete study data (`DELETE /validation/participant/{id}`).
- **Note on Current Evidence:** All automated checks ran against clean synthetic/Playwright test sessions that were deleted immediately after verification. Actual human satisfaction metrics must be gathered after launching the participant recruitment cohort.
