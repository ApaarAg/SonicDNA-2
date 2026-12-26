# SonicDNA-2 M7 — Spotify Integration & Approval Status

**Status:** Strictly isolated as an **optional, user-authorized export integration**; live Spotify OAuth & playlist export are **ENV-GATED** pending credentials and platform tier approvals.

## 1. Current Official Spotify Developer Policy Reality (Verified 2024–2026)

- **Personal Tier (formerly Development Mode):** Requires an active Spotify Premium owner account, capped at **5 authorized test users**, pooled account-level quotas, and `429` JSON `"reason": "QUOTA_EXCEEDED"`.
- **Business Tier (formerly Extended Quota):** Required for public multi-user launch; replaced the old 250k MAU rule with **Know Your Business (KYB)** verification.
- **Deprecated / Restricted Endpoints (NOT used in SonicDNA core):** `/v1/audio-features`, `/v1/audio-analysis`, `/v1/recommendations`, `/v1/artists/{id}/related-artists`, Browse/Featured Playlists.
- **Feb 2026 Export Endpoint Notes:** Legacy `PUT /v1/me/tracks`, `POST /v1/users/{id}/playlists`, and `POST /v1/playlists/{id}/tracks` have newer `/v1/me/library`, `/v1/me/playlists`, and `/v1/playlists/{id}/items` equivalents to migrate/validate once a Business Tier app is approved.

## 2. M7 Compliance & Security Hardening

- **Zero ML/AI/Assessment Coupling:** Assessment audio (24 original WAVs), 16D Sonic DNA profiles, 260-track `independent_catalog`, recommendation ranking, and Gemini prompts never ingest Spotify data.
- **Token Hygiene:** `token_security.py` decoupled from `GROQ_API_KEY` (`d8ec82d`); `POST /recommendations/playlist` reuses `_ensure_spotify_access_token` returning clean HTTP `401` on refresh failure instead of `500`.
- **`GET /spotify/capabilities`:** Explicitly reports `oauth_configured`, `demo_available`, and `access_tier_note` (`tier: "development_personal"`, `max_5_authorized_users: true`, `kyb_required_for_business_tier: true`, `deprecated_endpoints_not_used`).
