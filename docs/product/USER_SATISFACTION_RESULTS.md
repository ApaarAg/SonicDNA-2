# SonicDNA-2 M8 — Real User Satisfaction Results

**Status:** **`awaiting_real_participants`**  
**Live Endpoint Verified:** `GET http://127.0.0.1:8000/validation/summary` -> HTTP `200`, `participant_count: 0`, `rating_count: 0`, `paired_participant_count: 0`.

## Policy & Integrity Notice
No real opt-in human listeners have been recruited yet in this local environment. In accordance with M8 rules, **zero synthetic or fabricated listener satisfaction results are recorded here**.

Once opt-in participants complete Round 1 (enroll + blinded slate rating) and Round 2 (post-profile-update blinded slate rating) via `/validation/enroll` and `/validation/rate-slate`, aggregate metrics (mean satisfaction, relevance, discovery satisfaction, novelty/familiarity fit, context fit, Round 1 -> Round 2 paired deltas, and blinded strategy `A`/`B`/`C` win counts) will populate dynamically from `GET /validation/summary`.
