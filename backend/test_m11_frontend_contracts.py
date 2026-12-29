"""M11 Frontend UX, Listener Validation Alignment, Accessibility & Responsive CSS contracts.

Validates:
- Inline <script> syntax in frontend/index.html and frontend/login.html via `node --check`.
- Exact API payload/response contract alignment with backend/listener_validation.py.
- Account Lifecycle UI (GET /auth/export + DELETE /auth/me).
- Responsive header, mobile drawer, Atlas legend, share cards, shift legend, mini-player footer clearance.
- XSS escaping, CSS.escape(), encodeURIComponent(shareCode), and no `user_id: "anonymous"` fallback.
- Accessibility (button types, control labels, theme-pick aria-labels, Atlas keyboard nav, shift focus ring).
- Behavioral execution via `node` for API_URL origin fallback and unified normalizeGenome/normalizeGenomeFeatures.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from listener_validation import ListenerValidationService, create_validation_router

ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = ROOT / "frontend" / "index.html"
LOGIN_HTML = ROOT / "frontend" / "login.html"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _extract_inline_scripts(html: str) -> list[str]:
    return re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S | re.I)


def _strip_code_blocks(html: str) -> str:
    cleaned = re.sub(r"<script\b[^>]*>.*?</script>", "<script></script>", html, flags=re.S | re.I)
    return re.sub(r"<style\b[^>]*>.*?</style>", "<style></style>", cleaned, flags=re.S | re.I)


class _StaticA11yParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.buttons_missing_type: list[tuple[int, str | None]] = []
        self.raw_controls: list[tuple[int, str, str | None]] = []
        self.label_fors: set[str] = set()
        self.theme_picks_missing_label: list[str | None] = []
        self._label_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = dict(attrs)
        ln = self.getpos()[0]
        if tag == "label":
            self._label_depth += 1
            if d.get("for"):
                self.label_fors.add(d["for"])
        if tag == "button":
            if not d.get("type"):
                self.buttons_missing_type.append((ln, d.get("id")))
            if "theme-pick" in (d.get("class") or "") and not d.get("aria-label"):
                self.theme_picks_missing_label.append(d.get("data-theme"))
        if tag in ("input", "select", "textarea"):
            if self._label_depth == 0 and not d.get("aria-label") and not d.get("aria-labelledby"):
                self.raw_controls.append((ln, tag, d.get("id")))

    def handle_endtag(self, tag: str) -> None:
        if tag == "label" and self._label_depth > 0:
            self._label_depth -= 1

    @property
    def unlabeled_controls(self) -> list[tuple[int, str, str | None]]:
        return [
            (ln, tag, eid)
            for ln, tag, eid in self.raw_controls
            if not (eid and eid in self.label_fors)
        ]


def test_all_inline_scripts_pass_node_check():
    for path in (INDEX_HTML, LOGIN_HTML):
        scripts = _extract_inline_scripts(_read(path))
        assert scripts, f"Expected inline scripts in {path.name}"
        for idx, js in enumerate(scripts, 1):
            fd, tmp_name = tempfile.mkstemp(suffix=f"_{path.name}_{idx}.js")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(js)
                proc = subprocess.run(
                    ["node", "--check", tmp_name],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                assert proc.returncode == 0, f"{path.name} script #{idx} failed node --check: {proc.stderr}"
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)


def test_static_accessibility_contracts_index_and_login():
    for path in (INDEX_HTML, LOGIN_HTML):
        parser = _StaticA11yParser()
        parser.feed(_strip_code_blocks(_read(path)))
        assert parser.buttons_missing_type == [], f"{path.name} buttons missing type: {parser.buttons_missing_type}"
        assert parser.unlabeled_controls == [], f"{path.name} unlabeled controls: {parser.unlabeled_controls}"
        assert parser.theme_picks_missing_label == [], (
            f"{path.name} .theme-pick missing aria-label: {parser.theme_picks_missing_label}"
        )

    index_html = _read(INDEX_HTML)
    # Scene 8 Atlas SVG city nodes were replaced by the Originkit photo-card-globe component
    assert 'id="originkit-photo-card-globe-root"' in index_html
    assert 'id="worldmap"' not in index_html
    assert "#shift-scrub:focus-visible + #shift-thumb" in index_html
    assert 'id="shift-scrub"' in index_html and 'aria-label="Scrub evolution timeline"' in index_html
    assert 'id="account-modal"' in index_html and 'role="dialog"' in index_html


def test_listener_validation_frontend_html_and_backend_schema_alignment(tmp_path):
    html = _read(INDEX_HTML)

    # Required enrollment, comparison, slate, and deletion controls
    required_ids = [
        "val-consent-text",
        "val-privacy-rules",
        "val-familiarity",
        "val-novelty-openness",
        "val-primary-context",
        "val-mood",
        "val-consent-checkbox",
        "val-enroll-notes",
        "btn-val-enroll",
        "val-comp-pair-id",
        "val-comp-dimension",
        "val-comp-preference",
        "val-comp-clarity",
        "val-comp-notes",
        "btn-val-rate-comp",
        "val-slate-round",
        "val-slate-code",
        "val-slate-rating",
        "val-slate-relevance",
        "val-slate-discovery",
        "val-slate-familiarity",
        "val-slate-novelty",
        "val-slate-context-fit",
        "btn-val-rate-slate",
        "val-delete-id",
        "val-delete-seed",
        "btn-val-delete",
    ]
    for dom_id in required_ids:
        assert f'id="{dom_id}"' in html, f"Missing Listener Validation element #{dom_id}"

    # Verify JS uses exact backend schema keys and persists client-generated seed
    assert "crypto.randomUUID" in html
    assert "sonic_validation_seed" in html
    assert "res.participant_seed" not in html
    assert "infoRes.consent_statement" in html
    assert "infoRes.retention_policy" in html
    assert "infoRes.deletion_instructions" in html
    assert "infoRes.data_collected" in html
    assert "infoRes.data_not_collected" in html
    assert "sumRes.participant_count" in html
    assert "sumRes.comparison_rating_count" in html
    assert "sumRes.rating_count" in html
    assert "sumRes.assessment_completed_count" in html
    assert "infoRes.consent_disclosure" not in html
    assert "infoRes.privacy_rules" not in html
    assert "sumRes.total_participants" not in html
    assert "participant_seed=${encodeURIComponent(seed)}" in html
    assert "headers['X-Participant-Seed'] = seed;" in html

    # Replay the exact payloads sent by frontend/index.html against an isolated validation router
    service = ListenerValidationService(storage_path=tmp_path / "m11_val.db", salt="m11-test-salt")
    app = FastAPI()
    app.include_router(create_validation_router(service))
    seed = "m11-client-generated-uuid-seed"

    with TestClient(app) as client:
        info = client.get("/validation/info")
        assert info.status_code == 200
        info_data = info.json()
        for key in (
            "consent_statement",
            "retention_policy",
            "deletion_instructions",
            "data_collected",
            "data_not_collected",
        ):
            assert key in info_data and info_data[key]

        enroll = client.post(
            "/validation/enroll",
            json={
                "participant_seed": seed,
                "consent_given": True,
                "familiarity": 3,
                "novelty_openness": 4,
                "primary_context": "focus",
                "mood": "calm",
                "region": "global_english",
                "notes": "m11 contract check",
            },
        )
        assert enroll.status_code == 200, enroll.text
        edata = enroll.json()
        assert "participant_id" in edata
        assert "participant_seed" not in edata
        pid = edata["participant_id"]

        comp = client.post(
            "/validation/rate-comparison",
            json={
                "participant_seed": seed,
                "pair_id": "real_music_pair_01",
                "intended_dimension": "energy",
                "preference_choice": "prefer_a",
                "perceptual_clarity_rating": 5,
                "audio_source": "real_music",
                "notes": "clear energy contrast",
            },
        )
        assert comp.status_code == 200, comp.text

        slate = client.post(
            "/validation/rate-slate",
            json={
                "participant_seed": seed,
                "round_number": 1,
                "strategy_blind_code": "A",
                "satisfaction": 4,
                "track_relevance": 4,
                "discovery_satisfaction": 4,
                "familiarity_rating": 3,
                "novelty_rating": 4,
                "context_fit": 4,
            },
        )
        assert slate.status_code == 200, slate.text

        complete = client.post(
            "/validation/assessment-complete",
            json={
                "participant_seed": seed,
                "participant_id": pid,
                "assessment_completed": True,
                "audio_source": "real_music",
                "comparisons_completed": 8,
                "confidence_score": 0.85,
            },
        )
        assert complete.status_code == 200, complete.text

        summary = client.get("/validation/summary")
        assert summary.status_code == 200, summary.text
        sdata = summary.json()
        assert sdata["participant_count"] == 1
        assert sdata["comparison_rating_count"] == 1
        assert sdata["rating_count"] == 1
        assert sdata["assessment_completed_count"] == 1

        # Confirm why frontend omits X-Session-Token when seed is provided
        bad_delete = client.delete(
            f"/validation/participant/{pid}?participant_seed={seed}",
            headers={"X-Session-Token": "invalid-unrelated-token"},
        )
        assert bad_delete.status_code == 401

        deleted = client.delete(
            f"/validation/participant/{pid}?participant_seed={seed}",
            headers={"X-Participant-Seed": seed},
        )
        assert deleted.status_code == 200, deleted.text
        assert deleted.json()["deleted"] is True


def test_js_bugs_xss_responsive_account_and_audio_contracts():
    html = _read(INDEX_HTML)

    # Scene 7 stats bug fixed
    assert 'id="social-stat-users"' in html
    assert 'id="social-stat-clusters"' in html
    assert 'id="social-stat-similarity"' in html
    assert "querySelectorAll('#scene-7 .display')" not in html

    # user_id guard before /recommendations/generate
    assert not re.search(r'user_id\s*:\s*sonicState\.user_id\s*\|\|\s*["\']anonymous', html)
    assert "if (!sonicState.user_id && typeof window.ensureSessionToken === 'function')" in html

    # XSS escaping & CSS.escape & shareCode encoding
    # Scene 8 SVG worldmap nodes were replaced by Originkit photo-card-globe
    assert 'id="originkit-photo-card-globe-root"' in html
    assert 'data-city-id="${city.id}"' not in html
    assert "CSS.escape(selected)" in html
    assert "/share/${encodeURIComponent(shareCode)}" in html
    assert "/share/${shareCode}" not in html
    assert '`${API_URL}/images/${imgName}.png`' in html
    assert "const bgImage = `/images/" not in html

    # Responsive Header, Drawer, Atlas Container, Share Cards, Shift Legend, Mini-Player Footer Clearance
    assert "hidden lg:flex items-center gap-4 xl:gap-7" in html
    assert 'id="btn-mobile-nav"' in html
    assert 'aria-controls="mobile-nav-drawer"' in html
    assert 'id="mobile-nav-drawer"' in html
    assert "@media (max-width: 390px)" in html
    assert "h-[420px] sm:h-[520px] lg:h-[620px]" in html
    assert "w-full max-w-[280px]" in html
    assert "w-full max-w-[380px]" in html
    assert "style=\"width:280px;" not in html
    assert "style=\"width:380px;" not in html
    assert "flex flex-col md:flex-row md:items-center md:justify-between" in html
    assert "body.mini-player-open footer" in html
    assert "document.body.classList.add('mini-player-open')" in html
    assert "document.body.classList.remove('mini-player-open')" in html

    # Account lifecycle UI
    assert "Download My Data (JSON)" in html
    assert "/auth/export" in html
    assert "Delete My Account" in html
    assert "DELETE" in html and "/auth/me" in html
    assert 'id="btn-account-export"' in html
    assert 'id="btn-account-delete"' in html
    assert 'id="account-delete-password"' in html
    assert "sonicState.has_password" in html
    assert "requiresPwd ? { confirm_password: password } : {}" in html

    # Anchor navigation preserves persistent mini-player playback
    anchor_match = re.search(
        r"querySelectorAll\('a\[href\^=\"#scene-\"\]'\)\.forEach\(link => \{(.*?)\}\);",
        html,
        flags=re.S,
    )
    assert anchor_match is not None
    assert "stopAllAudio()" not in anchor_match.group(1)
    assert "stopClipAudio()" in anchor_match.group(1)

    # Scene 9 personalized message & Scene 12 CTA link
    assert "fetch(`${window.SONIC_API_BASE}/message/personalized`" in html
    assert not re.search(
        r'href="#scene-1"[^>]*>\s*<span[^>]*>Discover Your Sonic DNA',
        html,
        flags=re.S,
    )
    assert re.search(
        r'href="#scene-quiz"[^>]*>\s*<span[^>]*>Discover Your Sonic DNA',
        html,
        flags=re.S,
    )


def test_api_url_origin_fallback_behavior_in_both_frontends():
    for path in (INDEX_HTML, LOGIN_HTML):
        html = _read(path)
        assert 'src="/runtime-config.js"' in html, f"{path.name} must load /runtime-config.js"

    runtime_cfg = (ROOT / "frontend" / "runtime-config.js").read_text(encoding="utf-8")
    driver = f"""
const cases = [
  {{ name: 'override', loc: {{ hostname: 'app.sonicdna.io', protocol: 'https:', port: '', origin: 'https://app.sonicdna.io' }}, override: 'https://api.custom.dev/', meta: '', expected: 'https://api.custom.dev', configured: true }},
  {{ name: 'meta_override_on_vercel', loc: {{ hostname: 'sonic-dna-2.vercel.app', protocol: 'https:', port: '', origin: 'https://sonic-dna-2.vercel.app' }}, override: '', meta: 'https://api.sonicdna.example', expected: 'https://api.sonicdna.example', configured: true }},
  {{ name: 'invalid_proto_ignored', loc: {{ hostname: 'sonic-dna-2.vercel.app', protocol: 'https:', port: '', origin: 'https://sonic-dna-2.vercel.app' }}, override: 'javascript:alert(1)', meta: '', expected: '', configured: false }},
  {{ name: 'vercel_unconfigured_no_silent_origin_fallback', loc: {{ hostname: 'sonic-dna-2.vercel.app', protocol: 'https:', port: '', origin: 'https://sonic-dna-2.vercel.app' }}, override: '', meta: '', expected: '', configured: false }},
  {{ name: 'vercel_preview_unconfigured', loc: {{ hostname: 'sonic-dna-2-abc123.vercel.app', protocol: 'https:', port: '', origin: 'https://sonic-dna-2-abc123.vercel.app' }}, override: '', meta: '', expected: '', configured: false }},
  {{ name: 'non_local_https', loc: {{ hostname: 'app.sonicdna.io', protocol: 'https:', port: '', origin: 'https://app.sonicdna.io' }}, override: '', meta: '', expected: 'https://app.sonicdna.io', configured: true }},
  {{ name: 'non_local_http', loc: {{ hostname: 'sonic.internal', protocol: 'http:', port: '8080', origin: 'http://sonic.internal:8080' }}, override: '', meta: '', expected: 'http://sonic.internal:8080', configured: true }},
  {{ name: 'same_port_8000', loc: {{ hostname: '127.0.0.1', protocol: 'http:', port: '8000', origin: 'http://127.0.0.1:8000' }}, override: '', meta: '', expected: 'http://127.0.0.1:8000', configured: true }},
  {{ name: 'local_dev_other_port', loc: {{ hostname: 'localhost', protocol: 'http:', port: '5173', origin: 'http://localhost:5173' }}, override: '', meta: '', expected: 'http://127.0.0.1:8000', configured: true }},
  {{ name: 'file_proto', loc: {{ hostname: '', protocol: 'file:', port: '', origin: 'null' }}, override: '', meta: '', expected: 'http://127.0.0.1:8000', configured: true }},
];
for (const c of cases) {{
  const window = {{ location: c.loc, SONIC_API_URL: c.override || undefined }};
  const document = {{ querySelector: () => c.meta ? {{ getAttribute: () => c.meta }} : null }};
  const console = {{ warn: () => {{}} }};
  const fn = new Function('window', 'document', 'console', {json.dumps(runtime_cfg)});
  fn(window, document, console);
  if (window.SONIC_API_BASE !== c.expected || window.SONIC_CONFIG.configured !== c.configured) {{
    process.stderr.write(JSON.stringify({{ case: c.name, expected: c.expected, actual: window.SONIC_API_BASE, expectedConfigured: c.configured, actualConfigured: window.SONIC_CONFIG.configured }}) + '\\n');
    process.exit(1);
  }}
}}
process.stdout.write('OK');
"""
    proc = subprocess.run(["node", "-e", driver], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"runtime-config.js fallback mismatch: {proc.stderr or proc.stdout}"


def _extract_js_function(source: str, name: str) -> str:
    match = re.search(rf"function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{", source)
    assert match is not None, f"Could not locate JS function {name}"
    start = match.start()
    brace_start = match.end() - 1
    depth = 0
    for idx in range(brace_start, len(source)):
        ch = source[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return source[start : idx + 1]
    raise AssertionError(f"Unbalanced braces in JS function {name}")


def test_normalize_genome_functions_unified_scale():
    html = _read(INDEX_HTML)
    fn_features = _extract_js_function(html, "normalizeGenomeFeatures")
    fn_genome = _extract_js_function(html, "normalizeGenome")

    driver = f"""
{fn_features}
{fn_genome}
const sample = {{
  danceability: -2,
  energy: -1,
  valence: 0,
  acousticness: 0.5,
  instrumentalness: 1,
  speechiness: 2,
  tempo: null,
}};
const a = normalizeGenomeFeatures(sample);
const b = normalizeGenome(sample);
if (JSON.stringify(a) !== JSON.stringify(b)) {{
  console.error(JSON.stringify({{ a, b }}));
  process.exit(1);
}}
if (a.Valence !== 50 || a.Acousticness !== 63 || a.Instrumentalness !== 75 || a.Energy !== 25 || a.Danceability !== 2 || a.Speechiness !== 98 || a.Tempo !== 50) {{
  console.error(JSON.stringify({{ unexpected: a }}));
  process.exit(1);
}}
console.log(JSON.stringify(a));
"""
    proc = subprocess.run(["node", "-e", driver], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"normalizeGenome mismatch: {proc.stderr or proc.stdout}"
    parsed = json.loads(proc.stdout)
    assert parsed["Valence"] == 50
    assert parsed["Acousticness"] == 63
