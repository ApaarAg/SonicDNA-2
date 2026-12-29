"""
M11.8 Language Intelligence Engine for SonicDNA-2.

Provides canonical language metadata, region/ISO normalization, Unicode script
detection, evidence-based track language classification, strict constraint
matching, and targeted YouTube Music search query generation.

Design invariants:
- Never infer a track's language from country or artist nationality alone.
- Flag contradictory signals explicitly and cap confidence low when signals
  conflict or evidence is absent.
- Separate instrumental tracks and ambiguous/unknown metadata from verified
  vocal language matches.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

SUPPORTED_LANGUAGES: dict[str, dict[str, Any]] = {
    "tamil": {
        "label": "Tamil",
        "iso": "ta",
        "region_keys": ("india_tamil", "tamil_nadu", "south_india_tamil", "tamil"),
        "scripts": ("tamil",),
        "aliases": ("ta", "tam", "tamil", "kollywood", "tamizh", "தமிழ்"),
        "query_modifiers": ("Tamil film songs", "Tamil hits", "Tamil melody", "Kollywood songs"),
        "film_industry": "Kollywood",
    },
    "hindi": {
        "label": "Hindi",
        "iso": "hi",
        "region_keys": ("india_hindi", "north_india_hindi", "hindi"),
        "scripts": ("devanagari",),
        "aliases": ("hi", "hin", "hindi", "bollywood", "hindustani", "हिन्दी", "हिंदी"),
        "query_modifiers": ("Hindi film songs", "Bollywood hits", "Hindi melody", "Hindi songs"),
        "film_industry": "Bollywood",
    },
    "malayalam": {
        "label": "Malayalam",
        "iso": "ml",
        "region_keys": ("india_malayalam", "kerala", "south_india_malayalam", "malayalam"),
        "scripts": ("malayalam",),
        "aliases": ("ml", "mal", "malayalam", "mollywood", "മലയാളം"),
        "query_modifiers": ("Malayalam film songs", "Malayalam hits", "Mollywood songs", "Malayalam melody"),
        "film_industry": "Mollywood",
    },
    "telugu": {
        "label": "Telugu",
        "iso": "te",
        "region_keys": ("india_telugu", "andhra", "telangana", "south_india_telugu", "telugu"),
        "scripts": ("telugu",),
        "aliases": ("te", "tel", "telugu", "tollywood", "తెలుగు"),
        "query_modifiers": ("Telugu film songs", "Telugu hits", "Tollywood songs", "Telugu melody"),
        "film_industry": "Tollywood",
    },
    "kannada": {
        "label": "Kannada",
        "iso": "kn",
        "region_keys": ("india_kannada", "karnataka", "south_india_kannada", "kannada"),
        "scripts": ("kannada",),
        "aliases": ("kn", "kan", "kannada", "sandalwood", "ಕನ್ನಡ"),
        "query_modifiers": ("Kannada film songs", "Kannada hits", "Sandalwood songs", "Kannada melody"),
        "film_industry": "Sandalwood",
    },
    "bengali": {
        "label": "Bengali",
        "iso": "bn",
        "region_keys": ("india_bengali", "west_bengal", "bengal", "bangladesh", "bengali"),
        "scripts": ("bengali",),
        "aliases": ("bn", "ben", "bengali", "bangla", "বাংলা"),
        "query_modifiers": ("Bengali songs", "Bangla hits", "Bengali film songs", "Rabindra Sangeet"),
        "film_industry": "Tollywood (Bengali)",
    },
    "punjabi": {
        "label": "Punjabi",
        "iso": "pa",
        "region_keys": ("india_punjabi", "punjab", "punjabi"),
        "scripts": ("gurmukhi",),
        "aliases": ("pa", "pan", "punjabi", "panjabi", "pollywood", "ਪੰਜਾਬੀ"),
        "query_modifiers": ("Punjabi songs", "Punjabi hits", "Pollywood songs", "Punjabi pop"),
        "film_industry": "Pollywood",
    },
    "urdu": {
        "label": "Urdu",
        "iso": "ur",
        "region_keys": ("urdu", "pakistan_urdu", "india_urdu"),
        "scripts": ("arabic", "nastaliq"),
        "aliases": ("ur", "urd", "urdu", "lollywood", "اردو"),
        "query_modifiers": ("Urdu songs", "Urdu ghazal", "Coke Studio Urdu", "Urdu melody"),
        "film_industry": "Lollywood",
    },
    "marathi": {
        "label": "Marathi",
        "iso": "mr",
        "region_keys": ("india_marathi", "maharashtra", "marathi"),
        "scripts": ("devanagari",),
        "aliases": ("mr", "mar", "marathi", "मराठी"),
        "query_modifiers": ("Marathi songs", "Marathi hits", "Marathi film songs", "Marathi melody"),
        "film_industry": "Marathi Cinema",
    },
    "gujarati": {
        "label": "Gujarati",
        "iso": "gu",
        "region_keys": ("india_gujarati", "gujarat", "gujarati"),
        "scripts": ("gujarati",),
        "aliases": ("gu", "guj", "gujarati", "dhollywood", "ગુજરાતી"),
        "query_modifiers": ("Gujarati songs", "Gujarati hits", "Gujarati garba", "Gujarati film songs"),
        "film_industry": "Dhollywood",
    },
    "english": {
        "label": "English",
        "iso": "en",
        "region_keys": ("global_english", "english", "uk", "us", "usa", "global_pop"),
        "scripts": ("latin",),
        "aliases": ("en", "eng", "english"),
        "query_modifiers": ("English songs", "English hits", "English pop", "English acoustic"),
        "film_industry": None,
    },
    "spanish": {
        "label": "Spanish",
        "iso": "es",
        "region_keys": ("latin_america", "spanish", "global_spanish", "spain"),
        "scripts": ("latin",),
        "aliases": ("es", "spa", "spanish", "espanol", "español", "castellano", "latin"),
        "query_modifiers": ("Spanish songs", "Latin hits", "canciones en espanol", "Spanish pop"),
        "film_industry": None,
    },
    "arabic": {
        "label": "Arabic",
        "iso": "ar",
        "region_keys": ("arab_world", "global_arabic", "middle_east", "arabic", "mena"),
        "scripts": ("arabic",),
        "aliases": ("ar", "ara", "arabic", "arab", "khaleeji", "shaabi", "العربية"),
        "query_modifiers": ("Arabic songs", "Arabic hits", "Arabic pop", "Khaleeji songs"),
        "film_industry": None,
    },
    "korean": {
        "label": "Korean",
        "iso": "ko",
        "region_keys": ("korea", "south_korea", "global_korean", "korean", "kpop"),
        "scripts": ("hangul",),
        "aliases": ("ko", "kor", "korean", "k-pop", "kpop", "한국어"),
        "query_modifiers": ("Korean songs", "K-Pop hits", "K-Indie songs", "Korean OST"),
        "film_industry": "K-Pop",
    },
    "japanese": {
        "label": "Japanese",
        "iso": "ja",
        "region_keys": ("japan", "global_japanese", "japanese", "jpop"),
        "scripts": ("hiragana", "katakana"),
        "aliases": ("ja", "jpn", "japanese", "j-pop", "jpop", "日本語"),
        "query_modifiers": ("Japanese songs", "J-Pop hits", "Japanese indie", "Anime OST"),
        "film_industry": "J-Pop",
    },
    "french": {
        "label": "French",
        "iso": "fr",
        "region_keys": ("france", "global_french", "french", "francophone"),
        "scripts": ("latin",),
        "aliases": ("fr", "fra", "fre", "french", "francais", "français", "chanson"),
        "query_modifiers": ("French songs", "French pop", "chanson francaise", "French indie"),
        "film_industry": None,
    },
    "portuguese": {
        "label": "Portuguese",
        "iso": "pt",
        "region_keys": ("brazil", "portugal", "global_portuguese", "portuguese", "lusophone"),
        "scripts": ("latin",),
        "aliases": ("pt", "por", "portuguese", "portugues", "português", "brasileiro"),
        "query_modifiers": ("Portuguese songs", "Brazilian hits", "MPB songs", "Bossa Nova"),
        "film_industry": None,
    },
}

# Build fast lookup maps for normalization.
_NORMALIZE_MAP: dict[str, str] = {}
for _code, _meta in SUPPORTED_LANGUAGES.items():
    _NORMALIZE_MAP[_code] = _code
    _NORMALIZE_MAP[_meta["label"].lower()] = _code
    _NORMALIZE_MAP[_meta["iso"].lower()] = _code
    for _rk in _meta.get("region_keys", ()):
        _NORMALIZE_MAP[str(_rk).lower()] = _code
    for _alias in _meta.get("aliases", ()):
        _NORMALIZE_MAP[str(_alias).lower()] = _code

# Scripts that are legitimately shared between two supported languages.
_SHARED_SCRIPT_EQUIVALENTS: dict[str, set[str]] = {
    "hindi": {"marathi"},
    "marathi": {"hindi"},
    "arabic": {"urdu"},
    "urdu": {"arabic"},
}

# Non-language placeholder / control values that normalize to None.
_NON_LANGUAGE_TOKENS: set[str] = {
    "",
    "none",
    "null",
    "n/a",
    "unknown",
    "und",
    "undetermined",
    "any",
    "all",
    "global",
    "mixed",
    "multilingual",
    "multi",
    "bilingual",
    "instrumental",
    "no vocals",
    "other",
}

# Unicode script character ranges mapped to primary canonical language keys.
_SCRIPT_RANGES: tuple[tuple[str, tuple[tuple[int, int], ...]], ...] = (
    ("tamil", ((0x0B80, 0x0BFF),)),
    ("hindi", ((0x0900, 0x097F),)),  # Devanagari (shared with Marathi)
    ("malayalam", ((0x0D00, 0x0D7F),)),
    ("telugu", ((0x0C00, 0x0C7F),)),
    ("kannada", ((0x0C80, 0x0CFF),)),
    ("bengali", ((0x0980, 0x09FF),)),
    ("punjabi", ((0x0A00, 0x0A7F),)),  # Gurmukhi
    ("gujarati", ((0x0A80, 0x0AFF),)),
    (
        "arabic",
        (
            (0x0600, 0x06FF),
            (0x0750, 0x077F),
            (0x08A0, 0x08FF),
            (0xFB50, 0xFDFF),
            (0xFE70, 0xFEFF),
        ),
    ),
    ("korean", ((0xAC00, 0xD7AF), (0x1100, 0x11FF), (0x3130, 0x318F))),
    ("japanese", ((0x3040, 0x309F), (0x30A0, 0x30FF), (0x31F0, 0x31FF))),
)

# High-signal keywords/subgenres/tags per language (word-boundary matched).
_LANGUAGE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "tamil": (
        "tamil", "tamizh", "kollywood", "kuthu", "gaana", "dappankuthu",
        "chennai indie", "tamil melody", "tamil rap", "tamil pop", "tamil folk",
        "tamil ost", "tamil film", "tamil bgm",
    ),
    "hindi": (
        "hindi", "bollywood", "filmi", "hindustani", "bhajan", "hindi pop",
        "hindi indie", "hindi melody", "hindi rap", "hindi lofi", "hindi retro",
    ),
    "malayalam": (
        "malayalam", "mollywood", "malayalam melody", "malayalam indie",
        "malayalam rap", "mappila", "malayalam film", "malayalam pop",
    ),
    "telugu": (
        "telugu", "tollywood", "telugu melody", "telugu mass", "telugu indie",
        "telugu film", "telugu pop", "telugu rap",
    ),
    "kannada": (
        "kannada", "sandalwood", "kannada melody", "kannada indie",
        "kannada film", "kannada pop", "kannada rap", "janapada",
    ),
    "bengali": (
        "bengali", "bangla", "rabindra sangeet", "nazrul geeti", "baul",
        "bhatiali", "adhunik bangla", "kolkata indie", "bengali folk",
    ),
    "punjabi": (
        "punjabi", "panjabi", "bhangra", "pollywood", "giddha",
        "punjabi pop", "punjabi hip hop", "punjabi rap", "punjabi folk",
    ),
    "urdu": (
        "urdu", "lollywood", "urdu ghazal", "coke studio urdu", "urdu poetry",
        "naat", "hamd", "urdu pop",
    ),
    "marathi": (
        "marathi", "lavani", "abhang", "powada", "bhavgeet", "natyasangeet",
        "marathi film", "marathi pop", "marathi indie",
    ),
    "gujarati": (
        "gujarati", "garba", "dandiya", "sugam sangeet", "dhollywood",
        "gujarati folk", "gujarati film", "gujarati pop",
    ),
    "english": (
        "english", "uk garage", "britpop", "american pop", "indie folk",
        "country pop", "grunge", "classic rock",
    ),
    "spanish": (
        "spanish", "espanol", "español", "reggaeton", "salsa", "bachata",
        "cumbia", "bolero", "ranchera", "flamenco", "latin pop", "latin trap",
    ),
    "arabic": (
        "arabic", "khaleeji", "shaabi", "nasheed", "dabke", "tarab",
        "mahraganat", "rai", "mawwal", "arabic pop", "egyptian pop",
        "levantine", "maghrebi", "gulf pop", "oud vocal", "habibi",
    ),
    "korean": (
        "korean", "k-pop", "kpop", "k-indie", "k-rap", "k-rnb", "trot",
        "k-drama ost", "kdrama ost", "hangul",
    ),
    "japanese": (
        "japanese", "j-pop", "jpop", "j-rock", "jrock", "city pop", "enka",
        "shibuya-kei", "vocaloid", "anime ost", "visual kei",
    ),
    "french": (
        "french", "francais", "français", "chanson", "french pop",
        "french rap", "french touch", "variete francaise", "francophone",
    ),
    "portuguese": (
        "portuguese", "portugues", "português", "bossa nova", "mpb",
        "sertanejo", "samba", "pagode", "forro", "funk carioca", "fado",
        "brasileiro", "brazilian pop",
    ),
}

# Lower-confidence transliteration cues in Latin-script titles.
_TRANSLITERATION_CUES: dict[str, tuple[str, ...]] = {
    "tamil": ("kaadhal", "kadhal", "ennai", "unnai", "uyire", "nenjam", "mazhai", "kanmani", "anbe", "paattu", "thee"),
    "hindi": ("pyaar", "pyar", "dil", "ishq", "zindagi", "mohabbat", "tumhare", "sapna", "dhadkan", "teri", "meri"),
    "malayalam": ("pranayam", "mazhaye", "ormakal", "ente", "kannondu", "hridayam", "neela", "ponnin"),
    "telugu": ("prema", "gunde", "manasu", "chinnari", "telugammayi", "naatu", "pillaa"),
    "kannada": ("preethi", "manase", "nanna", "hrudaya", "kannadiga", "mungaru"),
    "punjabi": ("yaar", "sohnio", "sohneya", "mundeya", "kudiye", "jatt", "patiala"),
    "arabic": ("ya habibi", "ya leila", "ya albi", "habibti", "wallah", "yalla", "albi", "layali", "ghazalna"),
}

# Patterns indicating instrumental / non-vocal tracks.
_INSTRUMENTAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\binstrumental\b", re.IGNORECASE),
    re.compile(r"\bno\s+vocals?\b", re.IGNORECASE),
    re.compile(r"\bkaraoke\b", re.IGNORECASE),
    re.compile(r"\bbacking\s+track\b", re.IGNORECASE),
    re.compile(r"\btype\s+beat\b", re.IGNORECASE),
    re.compile(r"\blofi\s+beat\b", re.IGNORECASE),
    re.compile(r"\blo-fi\s+beat\b", re.IGNORECASE),
    re.compile(r"\borchestral\s+suite\b", re.IGNORECASE),
    re.compile(r"\bambient\s+soundscape\b", re.IGNORECASE),
    re.compile(r"\bpiano\s+(?:solo|version|cover|instrumental)\b", re.IGNORECASE),
    re.compile(r"\bviolin\s+(?:solo|cover|instrumental)\b", re.IGNORECASE),
    re.compile(r"\bguitar\s+(?:solo|instrumental)\b", re.IGNORECASE),
    re.compile(r"\bflute\s+(?:solo|instrumental|bgm)\b", re.IGNORECASE),
    re.compile(r"\bbgm\b", re.IGNORECASE),
)

_MULTILINGUAL_MARKERS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bmultilingual\b", re.IGNORECASE),
    re.compile(r"\bmulti[- ]language\b", re.IGNORECASE),
    re.compile(r"\bbilingual\b", re.IGNORECASE),
    re.compile(r"\bmixed\s+language\b", re.IGNORECASE),
    re.compile(r"\bpan[- ]india\b", re.IGNORECASE),
)

# Pre-compiled keyword regexes for deterministic matching.
_COMPILED_KEYWORDS: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    lang: [
        (kw, re.compile(rf"(?<!\w){re.escape(kw)}(?!\w)", re.IGNORECASE))
        for kw in keywords
    ]
    for lang, keywords in _LANGUAGE_KEYWORDS.items()
}

_COMPILED_TRANSLIT: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    lang: [
        (kw, re.compile(rf"(?<!\w){re.escape(kw)}(?!\w)", re.IGNORECASE))
        for kw in cues
    ]
    for lang, cues in _TRANSLITERATION_CUES.items()
}


def normalize_language_code(value: str | None) -> str | None:
    """
    Normalize a language name, ISO code, locale tag, film industry alias,
    or SonicDNA region key to its canonical key in ``SUPPORTED_LANGUAGES``.

    Returns ``None`` for empty, placeholder, or unrecognized values.
    """
    if value is None:
        return None
    raw = str(value).strip().lower()
    if not raw or raw in _NON_LANGUAGE_TOKENS:
        return None

    # Direct lookup first.
    if raw in _NORMALIZE_MAP:
        return _NORMALIZE_MAP[raw]

    # Normalize separators (hyphens/spaces -> underscores).
    underscored = re.sub(r"[\s\-]+", "_", raw)
    if underscored in _NORMALIZE_MAP:
        return _NORMALIZE_MAP[underscored]

    # Handle BCP-47 / locale tags like "ta-IN", "en_US", "pt-BR".
    prefix = re.split(r"[\-_]", raw, maxsplit=1)[0]
    if prefix in _NORMALIZE_MAP:
        return _NORMALIZE_MAP[prefix]

    return None


def detect_script_languages(text: str) -> dict[str, float]:
    """
    Detect non-Latin Unicode scripts in ``text`` and return proportional weights
    keyed by primary canonical language name.

    Covered scripts: Tamil, Devanagari (hindi), Malayalam, Telugu, Kannada,
    Bengali, Gurmukhi (punjabi), Gujarati, Arabic (arabic), Hangul (korean),
    and Hiragana/Katakana (japanese).
    """
    if not text:
        return {}

    counts: dict[str, int] = {}
    for ch in str(text):
        cp = ord(ch)
        for lang, ranges in _SCRIPT_RANGES:
            matched = False
            for start, end in ranges:
                if start <= cp <= end:
                    counts[lang] = counts.get(lang, 0) + 1
                    matched = True
                    break
            if matched:
                break

    total = sum(counts.values())
    if total == 0:
        return {}

    return {
        lang: round(count / total, 4)
        for lang, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    }


def _are_compatible_languages(lang_a: str, lang_b: str) -> bool:
    """Return True if two language codes are identical or legitimately share a script."""
    if lang_a == lang_b:
        return True
    return lang_b in _SHARED_SCRIPT_EQUIVALENTS.get(lang_a, set())


def _split_metadata_languages(raw_value: Any) -> tuple[list[str], bool, bool]:
    """
    Parse explicit metadata language field into:
    ``(canonical_languages, is_instrumental_meta, is_multilingual_meta)``.
    """
    if raw_value is None:
        return [], False, False

    if isinstance(raw_value, (list, tuple, set)):
        parts = [str(p).strip() for p in raw_value if str(p).strip()]
    else:
        text = str(raw_value).strip()
        if not text:
            return [], False, False
        parts = [p.strip() for p in re.split(r"[,;/|&+]+|\band\b", text, flags=re.IGNORECASE) if p.strip()]

    langs: list[str] = []
    is_inst = False
    is_multi = False

    for part in parts:
        low = part.lower()
        if low in {"instrumental", "no vocals", "no vocal", "karaoke"}:
            is_inst = True
            continue
        if low in {"mixed", "multilingual", "multi", "bilingual", "multi-language"}:
            is_multi = True
            continue
        code = normalize_language_code(part)
        if code and code not in langs:
            langs.append(code)

    if len(langs) >= 2:
        is_multi = True

    return langs, is_inst, is_multi


def _flatten_text_list(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple, set)):
        return " ".join(str(x) for x in value if x is not None)
    return str(value)


def _match_keywords(text: str) -> dict[str, list[str]]:
    if not text:
        return {}
    hits: dict[str, list[str]] = {}
    for lang, compiled_list in _COMPILED_KEYWORDS.items():
        found = [kw for kw, pat in compiled_list if pat.search(text)]
        if found:
            hits[lang] = found
    return hits


def _match_transliteration(text: str) -> dict[str, list[str]]:
    if not text:
        return {}
    hits: dict[str, list[str]] = {}
    for lang, compiled_list in _COMPILED_TRANSLIT.items():
        found = [kw for kw, pat in compiled_list if pat.search(text)]
        if found:
            hits[lang] = found
    return hits


def _extract_detected_languages_from_result(result: Mapping[str, Any]) -> set[str]:
    """Extract all supported language codes referenced in a classification result's evidence."""
    langs: set[str] = set()
    primary = result.get("language")
    if isinstance(primary, str) and primary in SUPPORTED_LANGUAGES:
        langs.add(primary)
    for item in result.get("evidence", ()):
        if not isinstance(item, str):
            continue
        parts = item.split(":")
        if len(parts) >= 2:
            cand = parts[1].strip().lower()
            if cand in SUPPORTED_LANGUAGES:
                langs.add(cand)
    return langs


def classify_track_language(track: Mapping[str, Any]) -> dict[str, Any]:
    """
    Classify a track's language using explicit metadata, Unicode script evidence,
    language/industry/genre tags, and transliteration cues.

    IMPORTANT: Never infers language from ``country``, ``artist_country``,
    ``nationality``, ``artist_nationality``, or ``origin`` fields.

    Returns dict with keys:
      - ``language``: canonical key, ``"instrumental"``, ``"multilingual"``, or ``"unknown"``
      - ``confidence``: float in ``[0.0, 1.0]``
      - ``source``: provenance label describing the dominant evidence
      - ``is_ambiguous``: bool
      - ``is_instrumental``: bool
      - ``is_multilingual``: bool
      - ``contradictory_signals``: bool
      - ``evidence``: list of concise machine-readable evidence strings
    """
    evidence: list[str] = []

    title = str(track.get("title") or track.get("track_name") or track.get("name") or "").strip()
    album = str(track.get("album") or track.get("album_name") or "").strip()
    artist = str(track.get("artist") or track.get("artist_name") or "").strip()
    genre_text = " ".join(
        part for part in (
            _flatten_text_list(track.get("genre")),
            _flatten_text_list(track.get("subgenre")),
            _flatten_text_list(track.get("tags")),
            _flatten_text_list(track.get("mood_tags")),
            _flatten_text_list(track.get("description")),
            _flatten_text_list(track.get("channel")),
            _flatten_text_list(track.get("label")),
        ) if part
    ).strip()

    # 1. Explicit metadata language (never country/nationality).
    raw_meta_lang = (
        track.get("language")
        or track.get("lang")
        or track.get("audio_language")
        or track.get("metadata_language")
        or track.get("track_language")
    )
    meta_langs, meta_inst, meta_multi = _split_metadata_languages(raw_meta_lang)
    for ml in meta_langs:
        evidence.append(f"metadata:{ml}")
    if meta_inst:
        evidence.append("metadata:instrumental")
    if meta_multi:
        evidence.append("metadata:multilingual")

    # 2. Instrumental detection.
    explicit_inst_flag = bool(track.get("is_instrumental")) or bool(track.get("instrumental"))
    vocal_status = str(track.get("vocal_status") or "").strip().lower()
    if vocal_status == "instrumental":
        explicit_inst_flag = True
    text_for_inst = " ".join(p for p in (title, genre_text) if p)
    text_inst_match = any(pat.search(text_for_inst) for pat in _INSTRUMENTAL_PATTERNS) if text_for_inst else False
    is_instrumental = meta_inst or explicit_inst_flag or text_inst_match
    if explicit_inst_flag and not meta_inst:
        evidence.append("flag:instrumental")
    elif text_inst_match and not meta_inst:
        evidence.append("title_or_tag:instrumental")

    # 3. Unicode script detection (title weighted highest, then album, then artist).
    title_scripts = detect_script_languages(title)
    album_scripts = detect_script_languages(album)
    artist_scripts = detect_script_languages(artist)

    script_scores: dict[str, float] = {}
    for lang, ratio in title_scripts.items():
        script_scores[lang] = script_scores.get(lang, 0.0) + ratio * 1.0
    for lang, ratio in album_scripts.items():
        script_scores[lang] = script_scores.get(lang, 0.0) + ratio * 0.45
    for lang, ratio in artist_scripts.items():
        script_scores[lang] = script_scores.get(lang, 0.0) + ratio * 0.2

    top_script_lang: str | None = None
    top_script_weight = 0.0
    if script_scores:
        ranked_scripts = sorted(script_scores.items(), key=lambda kv: (-kv[1], kv[0]))
        top_script_lang, top_script_weight = ranked_scripts[0]
        for lang, ratio in title_scripts.items():
            evidence.append(f"script_title:{lang}:{ratio:.2f}")
        for lang, ratio in album_scripts.items():
            evidence.append(f"script_album:{lang}:{ratio:.2f}")
        for lang, ratio in artist_scripts.items():
            evidence.append(f"script_artist:{lang}:{ratio:.2f}")

    # 4. Explicit language/industry/genre keyword matching.
    title_kw_hits = _match_keywords(title)
    tag_kw_hits = _match_keywords(genre_text)

    kw_scores: dict[str, float] = {}
    for lang, found in title_kw_hits.items():
        kw_scores[lang] = kw_scores.get(lang, 0.0) + 0.75 + 0.1 * min(len(found) - 1, 2)
        evidence.append(f"title_keyword:{lang}:{','.join(found)}")
    for lang, found in tag_kw_hits.items():
        kw_scores[lang] = kw_scores.get(lang, 0.0) + 0.65 + 0.1 * min(len(found) - 1, 2)
        evidence.append(f"tag_keyword:{lang}:{','.join(found)}")

    # 5. Transliteration cues (weak/moderate signal only).
    translit_hits = _match_transliteration(title)
    for lang, found in translit_hits.items():
        evidence.append(f"transliteration:{lang}:{','.join(found)}")

    # 6. Explicit multilingual cues in text.
    text_multi = any(pat.search(text_for_inst) for pat in _MULTILINGUAL_MARKERS) if text_for_inst else False
    if text_multi:
        evidence.append("text:multilingual")

    # 7. Handle instrumental tracks separately.
    if is_instrumental:
        return {
            "language": "instrumental",
            "confidence": 0.9 if (meta_inst or explicit_inst_flag) else 0.72,
            "source": "instrumental_signal",
            "is_ambiguous": False,
            "is_instrumental": True,
            "is_multilingual": False,
            "contradictory_signals": False,
            "evidence": evidence,
        }

    # Gather strong non-metadata signals.
    strong_signal_langs: set[str] = set()
    if title_scripts:
        for lang, ratio in title_scripts.items():
            if ratio >= 0.3:
                strong_signal_langs.add(lang)
    elif album_scripts:
        for lang, ratio in album_scripts.items():
            if ratio >= 0.5:
                strong_signal_langs.add(lang)
    for lang, score in kw_scores.items():
        if score >= 0.65:
            strong_signal_langs.add(lang)

    # Detect explicit multilingual tracks (multiple strong signals or metadata flag).
    distinct_all_langs: set[str] = set(meta_langs) | strong_signal_langs
    is_multilingual = bool(meta_multi or text_multi or len(meta_langs) >= 2)
    # Two strong script/keyword languages without explicit single-language metadata
    # also indicates multilingual content (unless they share a script like Hindi/Marathi).
    if not meta_langs and len(strong_signal_langs) >= 2:
        sorted_strong = sorted(strong_signal_langs)
        has_incompatible_pair = any(
            not _are_compatible_languages(sorted_strong[i], sorted_strong[j])
            for i in range(len(sorted_strong))
            for j in range(i + 1, len(sorted_strong))
        )
        if has_incompatible_pair:
            is_multilingual = True

    if is_multilingual and not (len(meta_langs) == 1 and strong_signal_langs and not meta_multi and not text_multi):
        # Single metadata conflicting with a strong different script is handled below as contradiction.
        return {
            "language": "multilingual",
            "confidence": 0.78 if (meta_multi or len(meta_langs) >= 2) else 0.62,
            "source": "metadata" if (meta_multi or len(meta_langs) >= 2) else "mixed_signals",
            "is_ambiguous": not (meta_multi or len(meta_langs) >= 2),
            "is_instrumental": False,
            "is_multilingual": True,
            "contradictory_signals": False,
            "evidence": evidence,
        }

    # 8. Check for contradictory signals between explicit metadata and strong script/title evidence.
    if len(meta_langs) == 1:
        meta_lang = meta_langs[0]
        conflicting_strong = [
            sl for sl in sorted(strong_signal_langs)
            if not _are_compatible_languages(meta_lang, sl)
        ]
        if conflicting_strong:
            evidence.append(f"conflict:metadata_{meta_lang}_vs_{','.join(conflicting_strong)}")

            # Prefer dominant title script as the reported language, else unknown.
            reported_lang = "unknown"
            if title_scripts:
                dominant_title_lang, dominant_title_ratio = max(title_scripts.items(), key=lambda kv: kv[1])
                if dominant_title_ratio >= 0.5 and not _are_compatible_languages(meta_lang, dominant_title_lang):
                    reported_lang = dominant_title_lang

            return {
                "language": reported_lang,
                "confidence": 0.25 if reported_lang != "unknown" else 0.15,
                "source": "contradictory",
                "is_ambiguous": True,
                "is_instrumental": False,
                "is_multilingual": False,
                "contradictory_signals": True,
                "evidence": evidence,
            }

        # Metadata agrees with or is not contradicted by script/keywords.
        conf = 0.72
        source = "metadata"
        agrees_script = any(_are_compatible_languages(meta_lang, sl) for sl in script_scores)
        agrees_kw = any(_are_compatible_languages(meta_lang, kl) for kl in kw_scores)
        agrees_translit = meta_lang in translit_hits

        if agrees_script and agrees_kw:
            conf = 0.98
            source = "metadata+script+tags"
        elif agrees_script:
            conf = 0.95
            source = "metadata+script"
        elif agrees_kw:
            conf = 0.90
            source = "metadata+tags"
        elif agrees_translit:
            conf = 0.80
            source = "metadata+transliteration"

        return {
            "language": meta_lang,
            "confidence": round(conf, 2),
            "source": source,
            "is_ambiguous": False,
            "is_instrumental": False,
            "is_multilingual": False,
            "contradictory_signals": False,
            "evidence": evidence,
        }

    # 9. No explicit metadata: combine script, keywords, and transliteration.
    if top_script_lang is not None and top_script_weight >= 0.3:
        # Disambiguate shared scripts via keywords (e.g., Marathi on Devanagari, Urdu on Arabic).
        chosen_lang = top_script_lang
        if kw_scores:
            compatible_kws = [
                (kl, ks) for kl, ks in kw_scores.items()
                if _are_compatible_languages(top_script_lang, kl)
            ]
            if compatible_kws:
                chosen_lang = max(compatible_kws, key=lambda kv: kv[1])[0]

        has_kw_support = any(_are_compatible_languages(chosen_lang, kl) for kl in kw_scores)
        conf = 0.92 if has_kw_support else (0.86 if top_script_lang in title_scripts else 0.72)
        return {
            "language": chosen_lang,
            "confidence": round(conf, 2),
            "source": "script+tags" if has_kw_support else "script",
            "is_ambiguous": False,
            "is_instrumental": False,
            "is_multilingual": False,
            "contradictory_signals": False,
            "evidence": evidence,
        }

    if kw_scores:
        best_kw_lang, best_kw_score = max(kw_scores.items(), key=lambda kv: kv[1])
        has_translit_support = best_kw_lang in translit_hits
        conf = min(0.84, 0.66 + (0.08 if best_kw_score >= 1.2 else 0.0) + (0.08 if has_translit_support else 0.0))
        return {
            "language": best_kw_lang,
            "confidence": round(conf, 2),
            "source": "tags+transliteration" if has_translit_support else "tags",
            "is_ambiguous": conf < 0.6,
            "is_instrumental": False,
            "is_multilingual": False,
            "contradictory_signals": False,
            "evidence": evidence,
        }

    if translit_hits:
        best_tr_lang, best_tr_terms = max(translit_hits.items(), key=lambda kv: len(kv[1]))
        # Transliteration alone is never high confidence.
        conf = min(0.55, 0.38 + 0.08 * min(len(best_tr_terms) - 1, 2))
        return {
            "language": best_tr_lang,
            "confidence": round(conf, 2),
            "source": "transliteration",
            "is_ambiguous": True,
            "is_instrumental": False,
            "is_multilingual": False,
            "contradictory_signals": False,
            "evidence": evidence,
        }

    # 10. No usable language evidence found.
    # Remember: country/nationality alone MUST NOT produce a classification.
    if distinct_all_langs:
        # Defensive fallback (unreachable with current logic).
        return {
            "language": "unknown",
            "confidence": 0.1,
            "source": "none",
            "is_ambiguous": True,
            "is_instrumental": False,
            "is_multilingual": False,
            "contradictory_signals": False,
            "evidence": evidence,
        }

    return {
        "language": "unknown",
        "confidence": 0.0,
        "source": "none",
        "is_ambiguous": True,
        "is_instrumental": False,
        "is_multilingual": False,
        "contradictory_signals": False,
        "evidence": evidence,
    }


def matches_language_constraint(
    track: Mapping[str, Any],
    target_language: str | None,
    *,
    allow_multilingual: bool = False,
    allow_instrumental: bool = False,
) -> tuple[bool, float, str]:
    """
    Evaluate whether ``track`` satisfies the requested ``target_language``.

    Returns ``(is_match, score_multiplier_or_bonus, reason)``:
    - Clear mismatches and contradictory signals return ``(False, 0.0, reason)``.
    - Verified/likely matches return ``(True, multiplier, reason)``.
    - Instrumental and ambiguous tracks are handled transparently with lower
      multipliers rather than claiming verified vocal matches.
    """
    if target_language is None:
        return True, 0.0, "no_language_constraint"

    raw_target = str(target_language).strip().lower()
    if not raw_target or raw_target in {"any", "all", "global"}:
        return True, 0.0, "no_language_constraint"

    target = normalize_language_code(target_language)
    if target is None:
        return False, 0.0, f"unsupported_target_language:{raw_target}"

    classification = classify_track_language(track)
    detected = classification["language"]
    confidence = float(classification["confidence"])
    is_ambiguous = bool(classification["is_ambiguous"])
    is_instrumental = bool(classification["is_instrumental"])
    is_multilingual = bool(classification["is_multilingual"])
    contradictory = bool(classification["contradictory_signals"])

    if contradictory:
        return False, 0.0, f"contradictory_language_signals:{target}"

    if is_instrumental:
        if allow_instrumental:
            return True, 0.35, f"instrumental_allowed:{target}"
        return False, 0.0, f"instrumental_excluded:{target}"

    if is_multilingual:
        if not allow_multilingual:
            return False, 0.0, f"multilingual_excluded:{target}"
        present_langs = _extract_detected_languages_from_result(classification)
        if target in present_langs:
            return True, 0.65, f"multilingual_match:{target}"
        return False, 0.0, f"multilingual_mismatch:{target}"

    if detected == target:
        if confidence >= 0.75:
            return True, 1.0, f"verified_language_match:{target}"
        if confidence >= 0.5:
            return True, 0.75, f"likely_language_match:{target}"
        return True, 0.45, f"weak_language_match:{target}"

    if detected == "unknown" or is_ambiguous:
        # Unknown/ambiguous tracks with no contradiction receive a low score
        # multiplier instead of being falsely labeled as verified matches.
        return True, 0.2, f"ambiguous_language_low_confidence:{target}"

    return False, 0.0, f"language_mismatch:expected_{target}_got_{detected}"


def build_language_search_queries(
    target_language: str | None,
    base_terms: Sequence[str] = (),
    *,
    mood: str | None = None,
    genre: str | None = None,
    include_indie: bool = True,
) -> list[str]:
    """
    Generate deduplicated, targeted YouTube Music search queries for a language
    and optional base terms, mood, genre, and independent artist variants.
    """
    lang_code = normalize_language_code(target_language)
    clean_base = [str(t).strip() for t in base_terms if str(t).strip()]
    clean_mood = str(mood).strip() if mood and str(mood).strip() else None
    clean_genre = str(genre).strip() if genre and str(genre).strip() else None

    queries: list[str] = []
    seen: set[str] = set()

    def _add(query: str) -> None:
        normalized = " ".join(query.split()).strip()
        if not normalized:
            return
        key = normalized.lower()
        if key not in seen:
            seen.add(key)
            queries.append(normalized)

    if lang_code and lang_code in SUPPORTED_LANGUAGES:
        meta = SUPPORTED_LANGUAGES[lang_code]
        label = str(meta["label"])
        film_industry = meta.get("film_industry")
        modifiers = tuple(meta.get("query_modifiers", ()))

        # 1. Primary base terms combined with language.
        for term in clean_base:
            if label.lower() in term.lower():
                _add(term)
            else:
                _add(f"{label} {term}")

        # 2. Mood / genre specific language queries.
        if clean_mood and clean_genre:
            _add(f"{label} {clean_mood} {clean_genre} songs")
        elif clean_mood:
            _add(f"{label} {clean_mood} songs")
        elif clean_genre:
            _add(f"{label} {clean_genre} songs")

        # 3. Canonical language modifiers (film songs, hits, melody, etc.).
        for mod in modifiers:
            _add(str(mod))

        # 4. Film industry specific query if distinct from modifiers.
        if film_industry:
            _add(f"{film_industry} {clean_mood or 'hits'} songs" if clean_mood else f"{film_industry} songs")

        # 5. Independent artists query.
        if include_indie:
            if clean_mood:
                _add(f"independent {label} {clean_mood} artists")
            else:
                _add(f"independent {label} artists")
    else:
        for term in clean_base:
            _add(term)
        if clean_mood and clean_genre:
            _add(f"{clean_mood} {clean_genre} songs")
        elif clean_mood:
            _add(f"{clean_mood} songs")
        elif clean_genre:
            _add(f"{clean_genre} songs")
        if include_indie:
            _add("independent artists songs")

    return queries
