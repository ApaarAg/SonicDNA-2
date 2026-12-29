"""
M11.8 Language Accuracy Engine Regression Test Suite.

Validates canonical language metadata, normalization, Unicode script detection,
evidence-based classification, strict mismatch rejection, instrumental and
multilingual handling, contradiction detection, and search query generation.
"""

from __future__ import annotations

import pytest

from language_intelligence import (
    SUPPORTED_LANGUAGES,
    build_language_search_queries,
    classify_track_language,
    detect_script_languages,
    matches_language_constraint,
    normalize_language_code,
)

REQUIRED_LANGUAGES = (
    "tamil",
    "hindi",
    "malayalam",
    "telugu",
    "kannada",
    "bengali",
    "punjabi",
    "urdu",
    "marathi",
    "gujarati",
    "english",
    "spanish",
    "arabic",
    "korean",
    "japanese",
    "french",
    "portuguese",
)


def test_supported_languages_schema_and_film_industries():
    for code in REQUIRED_LANGUAGES:
        assert code in SUPPORTED_LANGUAGES, f"Missing required language: {code}"
        meta = SUPPORTED_LANGUAGES[code]
        for key in ("label", "iso", "region_keys", "scripts", "aliases", "query_modifiers", "film_industry"):
            assert key in meta, f"Missing key {key!r} for language {code!r}"
        assert meta["label"]
        assert meta["iso"]
        assert len(meta["region_keys"]) >= 1
        assert len(meta["query_modifiers"]) >= 1

    assert SUPPORTED_LANGUAGES["tamil"]["film_industry"] == "Kollywood"
    assert SUPPORTED_LANGUAGES["hindi"]["film_industry"] == "Bollywood"
    assert SUPPORTED_LANGUAGES["malayalam"]["film_industry"] == "Mollywood"
    assert SUPPORTED_LANGUAGES["telugu"]["film_industry"] == "Tollywood"
    assert SUPPORTED_LANGUAGES["kannada"]["film_industry"] == "Sandalwood"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("india_tamil", "tamil"),
        ("tamil_nadu", "tamil"),
        ("ta", "tamil"),
        ("ta-IN", "tamil"),
        ("Kollywood", "tamil"),
        ("arab_world", "arabic"),
        ("global_arabic", "arabic"),
        ("middle_east", "arabic"),
        ("ar-SA", "arabic"),
        ("global_english", "english"),
        ("en_US", "english"),
        ("india_hindi", "hindi"),
        ("Bollywood", "hindi"),
        ("india_malayalam", "malayalam"),
        ("Mollywood", "malayalam"),
        ("india_telugu", "telugu"),
        ("Tollywood", "telugu"),
        ("india_kannada", "kannada"),
        ("Sandalwood", "kannada"),
        ("india_bengali", "bengali"),
        ("Bangla", "bengali"),
        ("india_punjabi", "punjabi"),
        ("ur", "urdu"),
        ("mr", "marathi"),
        ("gu", "gujarati"),
        ("es-MX", "spanish"),
        ("ko-KR", "korean"),
        ("ja-JP", "japanese"),
        ("fr-FR", "french"),
        ("pt-BR", "portuguese"),
        (None, None),
        ("", None),
        ("unknown", None),
        ("instrumental", None),
        ("multilingual", None),
        ("any", None),
    ],
)
def test_normalize_language_code(raw, expected):
    assert normalize_language_code(raw) == expected


def test_detect_script_languages_all_unicode_ranges():
    assert detect_script_languages("தமிழ் பாடல்").get("tamil", 0.0) == 1.0
    assert detect_script_languages("हिंदी गीत").get("hindi", 0.0) == 1.0
    assert detect_script_languages("മലയാളം ഗാനം").get("malayalam", 0.0) == 1.0
    assert detect_script_languages("తెలుగు పాట").get("telugu", 0.0) == 1.0
    assert detect_script_languages("ಕನ್ನಡ ಹಾಡು").get("kannada", 0.0) == 1.0
    assert detect_script_languages("বাংলা গান").get("bengali", 0.0) == 1.0
    assert detect_script_languages("ਪੰਜਾਬੀ ਗੀਤ").get("punjabi", 0.0) == 1.0
    assert detect_script_languages("ગુજરાતી ગીત").get("gujarati", 0.0) == 1.0
    assert detect_script_languages("أغنية عربية جميلة").get("arabic", 0.0) == 1.0
    assert detect_script_languages("한국어 노래").get("korean", 0.0) == 1.0
    assert detect_script_languages("やさしいうた カタカナ").get("japanese", 0.0) == 1.0
    assert detect_script_languages("Plain English Title") == {}
    assert detect_script_languages("") == {}


def test_tamil_rejects_arabic_explicit_script_and_contradictory():
    # 1. Explicit Arabic metadata
    arabic_meta = {"title": "Desert Breeze", "artist": "Tariq", "language": "Arabic"}
    ok, mult, reason = matches_language_constraint(arabic_meta, "tamil")
    assert ok is False
    assert mult == 0.0
    assert "mismatch" in reason

    # 2. Arabic script title with missing metadata
    arabic_script = {"title": "أغنية عربية ليلية", "artist": "Noor"}
    cls_script = classify_track_language(arabic_script)
    assert cls_script["language"] == "arabic"
    assert cls_script["confidence"] >= 0.75
    ok, mult, reason = matches_language_constraint(arabic_script, "tamil")
    assert ok is False
    assert mult == 0.0
    assert "mismatch" in reason

    # 3. Contradictory metadata claiming Tamil while title is Arabic script
    contradictory = {
        "title": "أغنية خليجية جديدة",
        "artist": "Sami",
        "language": "Tamil",
        "tags": ["khaleeji"],
    }
    cls_contra = classify_track_language(contradictory)
    assert cls_contra["contradictory_signals"] is True
    assert cls_contra["is_ambiguous"] is True
    assert cls_contra["confidence"] <= 0.35
    ok, mult, reason = matches_language_constraint(contradictory, "tamil")
    assert ok is False
    assert mult == 0.0
    assert "contradictory" in reason

    # 4. Valid Tamil track should pass with high multiplier
    valid_tamil = {"title": "காதல் மழை", "artist": "Composer", "language": "Tamil"}
    ok, mult, reason = matches_language_constraint(valid_tamil, "india_tamil")
    assert ok is True
    assert mult == 1.0
    assert "verified_language_match:tamil" == reason


def test_hindi_rejects_unrelated_regional_music():
    tracks = [
        {"title": "தமிழ் இசை", "artist": "Artist A", "language": "Tamil"},
        {"title": "മലയാളം മെലഡി", "artist": "Artist B", "language": "Malayalam"},
        {"title": "يا حبيبي الليل", "artist": "Artist C", "subgenre": "khaleeji shaabi"},
    ]
    for track in tracks:
        ok, mult, reason = matches_language_constraint(track, "hindi")
        assert ok is False, f"Expected Hindi to reject {track}, got {(ok, mult, reason)}"
        assert mult == 0.0

    valid_hindi = {"title": "दिल की बात", "artist": "Artist D", "language": "Hindi"}
    ok, mult, reason = matches_language_constraint(valid_hindi, "india_hindi")
    assert ok is True
    assert mult == 1.0


def test_malayalam_rejects_tamil_only_results():
    tamil_only = {"title": "Vennila Night", "artist": "Singer", "language": "Tamil", "tags": ["kollywood"]}
    ok, mult, reason = matches_language_constraint(tamil_only, "malayalam")
    assert ok is False
    assert mult == 0.0
    assert "expected_malayalam_got_tamil" in reason

    tamil_script = {"title": "தமிழ் காதல்", "artist": "Singer"}
    ok, mult, reason = matches_language_constraint(tamil_script, "malayalam")
    assert ok is False
    assert mult == 0.0

    valid_malayalam = {"title": "മഴത്തുള്ളി", "artist": "Singer", "language": "Malayalam"}
    ok, mult, _ = matches_language_constraint(valid_malayalam, "malayalam")
    assert ok is True
    assert mult == 1.0


def test_multilingual_explicit_behavior():
    ml_track = {
        "title": "Monsoon Fusion",
        "artist": "Band X",
        "language": "Tamil, Malayalam",
    }
    cls = classify_track_language(ml_track)
    assert cls["is_multilingual"] is True
    assert cls["language"] == "multilingual"

    # Excluded by default
    ok, mult, reason = matches_language_constraint(ml_track, "malayalam", allow_multilingual=False)
    assert ok is False
    assert mult == 0.0
    assert "multilingual_excluded" in reason

    # Allowed when explicitly requested and target is present
    ok, mult, reason = matches_language_constraint(ml_track, "malayalam", allow_multilingual=True)
    assert ok is True
    assert 0.5 <= mult < 1.0
    assert "multilingual_match:malayalam" == reason

    # Rejected even when allow_multilingual=True if target language is NOT in track
    ok, mult, reason = matches_language_constraint(ml_track, "arabic", allow_multilingual=True)
    assert ok is False
    assert mult == 0.0
    assert "multilingual_mismatch" in reason


def test_instrumental_handled_separately():
    inst_track = {
        "title": "Midnight Flute Solo (Instrumental)",
        "artist": "Studio Ensemble",
        "genre": "Instrumental",
        "is_instrumental": True,
    }
    cls = classify_track_language(inst_track)
    assert cls["is_instrumental"] is True
    assert cls["language"] == "instrumental"

    ok, mult, reason = matches_language_constraint(inst_track, "tamil", allow_instrumental=False)
    assert ok is False
    assert mult == 0.0
    assert "instrumental_excluded" in reason

    ok, mult, reason = matches_language_constraint(inst_track, "tamil", allow_instrumental=True)
    assert ok is True
    assert 0.0 < mult < 0.5
    assert "instrumental_allowed" in reason


def test_missing_metadata_and_contradictory_signals_low_confidence():
    empty_meta = {"title": "Track 01", "artist": "Unknown Artist"}
    cls = classify_track_language(empty_meta)
    assert cls["language"] == "unknown"
    assert cls["is_ambiguous"] is True
    assert cls["confidence"] == 0.0
    assert cls["contradictory_signals"] is False

    # Ambiguous track must NOT claim verified match
    ok, mult, reason = matches_language_constraint(empty_meta, "tamil")
    assert ok is True
    assert mult < 0.5
    assert "ambiguous" in reason

    # Contradictory metadata vs strong keyword
    contra_kw = {
        "title": "Classic Tamil Kollywood Hits",
        "artist": "DJ Mix",
        "language": "Arabic",
    }
    cls_contra = classify_track_language(contra_kw)
    assert cls_contra["contradictory_signals"] is True
    assert cls_contra["confidence"] <= 0.35
    assert cls_contra["is_ambiguous"] is True


def test_country_and_nationality_alone_never_classify_language():
    tracks = [
        {"title": "Sunset Highway", "artist": "Alex", "country": "India", "artist_nationality": "Indian"},
        {"title": "City Lights", "artist": "Omar", "country": "UAE", "artist_country": "Saudi Arabia"},
        {"title": "Morning Echo", "artist": "Kenji", "origin": "Japan", "region": "japan"},
    ]
    for track in tracks:
        cls = classify_track_language(track)
        assert cls["language"] == "unknown", f"Country/nationality leaked into {cls} for {track}"
        assert cls["confidence"] == 0.0
        assert cls["is_ambiguous"] is True


def test_shared_scripts_are_not_contradictory():
    marathi_track = {"title": "मराठी गाणे", "artist": "Singer", "language": "Marathi"}
    cls_mr = classify_track_language(marathi_track)
    assert cls_mr["contradictory_signals"] is False
    assert cls_mr["language"] == "marathi"
    assert cls_mr["confidence"] >= 0.9

    urdu_track = {"title": "خوبصورت غزل", "artist": "Singer", "language": "Urdu"}
    cls_ur = classify_track_language(urdu_track)
    assert cls_ur["contradictory_signals"] is False
    assert cls_ur["language"] == "urdu"
    assert cls_ur["confidence"] >= 0.9


@pytest.mark.parametrize(
    ("lang", "expected_token"),
    [
        ("tamil", "Tamil"),
        ("hindi", "Hindi"),
        ("malayalam", "Malayalam"),
        ("telugu", "Telugu"),
        ("kannada", "Kannada"),
        ("bengali", "Bengali"),
        ("punjabi", "Punjabi"),
        ("english", "English"),
        ("arabic", "Arabic"),
    ],
)
def test_build_language_search_queries(lang, expected_token):
    queries = build_language_search_queries(
        lang,
        base_terms=["late night"],
        mood="melancholic",
        include_indie=True,
    )
    assert len(queries) >= 4
    # All queries must be unique (case-insensitive)
    lowered = [q.lower() for q in queries]
    assert len(lowered) == len(set(lowered))
    assert any(expected_token.lower() in q.lower() for q in queries)
    assert any("independent" in q.lower() for q in queries)
    assert any("melancholic" in q.lower() for q in queries)
