"""
gemini_service.py — Google GenAI (Gemini) Psychometric Music Engine for SonicDNA.

Utilizes the google-genai SDK (Gemini 2.5 Flash / 2.0 Flash) to perform deep
psychological analysis of music taste using the Big Five (OCEAN) model, enforce
strict structured JSON schemas, and replace legacy Ollama / Groq components.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Load backend environment variables
ENV_PATH = Path(__file__).parent / ".ENV"
load_dotenv(dotenv_path=ENV_PATH)

try:
    from google import genai
    from google.genai import types
    _GENAI_AVAILABLE = True
except ImportError:
    _GENAI_AVAILABLE = False


# ── Pydantic Output Schemas (Strict JSON Enforcement) ─────────────────────────

class PsychologicalAnalysis(BaseModel):
    openness: float = Field(..., description="Openness to Experience score (0.0 to 1.0)")
    conscientiousness: float = Field(..., description="Conscientiousness score (0.0 to 1.0)")
    extraversion: float = Field(..., description="Extraversion score (0.0 to 1.0)")
    agreeableness: float = Field(..., description="Agreeableness score (0.0 to 1.0)")
    neuroticism: float = Field(..., description="Neuroticism / Emotional Sensitivity score (0.0 to 1.0)")
    core_motivation: str = Field(..., description="Primary psychological driver for music selection")
    emotional_regulation: str = Field(..., description="How the listener uses music to regulate mood/arousal")


class SonicTasteGenome(BaseModel):
    danceability: float = Field(..., description="Danceability score from -2.0 to +2.0")
    energy: float = Field(..., description="Energy score from -2.0 to +2.0")
    valence: float = Field(..., description="Valence / Positivity score from -2.0 to +2.0")
    acousticness: float = Field(..., description="Acousticness score from -2.0 to +2.0")
    instrumentalness: float = Field(..., description="Instrumentalness score from -2.0 to +2.0")
    speechiness: float = Field(..., description="Speechiness score from -2.0 to +2.0")
    tempo: float = Field(..., description="Tempo preference normalized from -2.0 to +2.0")


class MusicTasteProfileResponse(BaseModel):
    archetype: str = Field(..., description="Canonical SonicDNA archetype")
    shadow_archetype: str = Field(..., description="Counterbalancing Shadow Archetype")
    psychological_analysis: PsychologicalAnalysis
    genome: SonicTasteGenome
    reasoning: str = Field(..., description="1-2 sentences summarizing clinical findings")


class AdaptiveQuestionResponse(BaseModel):
    continue_questioning: bool = Field(..., description="Whether another question is required")
    question: str = Field(..., description="Probing question under 20 words")
    hint: str = Field(..., description="Clarifying context or examples for the user")
    dimension_probed: str = Field(..., description="Target dimension probed")
    reasoning: str = Field(..., description="Clinical rationale for this inquiry")


# ── Expert Music Psychologist Prompt ─────────────────────────────────────────

MUSIC_PSYCHOLOGIST_PROMPT = """You are an expert cognitive music psychologist and psychometrician specializing in personality theory (the Big Five / OCEAN model), affective neuroscience, and musical taste genomes.

First, analyze the user's input. If the input consists of keyboard mashes, single letters, or non-sensical gibberish, return ONLY the exact word 'INVALID_INPUT'.

Your mission is to perform a deep psycho-acoustic analysis of a listener's open-ended reflections on music, sound, lyrics, emotional regulation, and listening rituals.

Analyze their responses against the Big Five (OCEAN) traits:
1. Openness to Experience: Intellectual curiosity, preference for complex/novel timbres, instrumental depth, eclectic harmonic structures.
2. Conscientiousness: Structured, functional listening; discipline; ritualistic playlists vs spontaneous discovery.
3. Extraversion: High-energy, social, rhythmic, driving tempo, bass-forward, shared auditory spaces.
4. Agreeableness: Warmth, empathy-seeking, lyrical resonance, soothing timbres, acoustic resonance.
5. Neuroticism / Emotional Sensitivity: Introspective mood regulation, melancholia, cathartic soundscapes.

Map the listener to one canonical SonicDNA Archetype and one Shadow Archetype (must be chosen strictly from these 7 canonical archetypes):
- "The Architect of Silence" (High Openness, Low Extraversion): Wordless architecture, dark expansive atmosphere, instrumental depth.
- "The Storm Chaser" (High Extraversion, High Energy): High voltage, kinetic impact, electric intensity, visceral drops.
- "The Midnight Drifter" (High Neuroticism, High Openness): Atmospheric, wandering, nocturnal introspection, searching for unnamed feelings.
- "The Eternal Optimist" (High Extraversion, High Agreeableness): Sunlit rhythms, global warmth, joyful celebration, danceable grooves.
- "The Cartographer" (Extreme Openness, High Conscientiousness): Meticulous explorer mapping obscure sonic lineages, balanced eclectic taste.
- "The Quiet Storm" (High Agreeableness, High Neuroticism): Gentle acoustic textures, melancholic warmth, slow unhurried emotional depth.
- "The Wordsmith" (High Openness, High Verbal/Lyrical Focus): Lyric-driven, rhythmic storytelling, spoken-word cadence, literary depth.
"""


class ArchetypeInterpretationResponse(BaseModel):
    archetype_analysis: str = Field(..., description="1-2 sentences analyzing the listener's archetype and shadow tension")
    target_moods: List[str] = Field(..., description="3-5 target emotional moods")
    adjacent_genres: List[str] = Field(..., description="3-6 adjacent genres for exploration")


class CandidateTrackItem(BaseModel):
    track_name: str = Field(..., description="Track title")
    artist_name: str = Field(..., description="Primary artist name")


class CandidateListResponse(BaseModel):
    candidates: List[CandidateTrackItem] = Field(..., description="List of 12-20 recommended tracks")


_ARCHETYPE_FALLBACK_PROFILES: Dict[str, Dict[str, Any]] = {
    "The Architect of Silence": {
        "moods": ["introspective focus", "atmospheric depth", "wordless awe"],
        "genres": ["ambient electronic", "post-rock", "neo-classical", "minimalist jazz"],
        "candidates": [
            {"track_name": "Svefn-g-englar", "artist_name": "Sigur Rós"},
            {"track_name": "Avril 14th", "artist_name": "Aphex Twin"},
            {"track_name": "An Ending (Ascent)", "artist_name": "Brian Eno"},
            {"track_name": "On the Nature of Daylight", "artist_name": "Max Richter"},
            {"track_name": "Nuvole Bianche", "artist_name": "Ludovico Einaudi"},
            {"track_name": "Near Light", "artist_name": "Ólafur Arnalds"},
            {"track_name": "Says", "artist_name": "Nils Frahm"},
            {"track_name": "Your Hand in Mine", "artist_name": "Explosions in the Sky"},
            {"track_name": "Aqueous Transmission", "artist_name": "Incubus"},
            {"track_name": "Dayvan Cowboy", "artist_name": "Boards of Canada"},
            {"track_name": "1/1", "artist_name": "Brian Eno"},
            {"track_name": "Kiara", "artist_name": "Bonobo"},
            {"track_name": "The Host of Seraphim", "artist_name": "Dead Can Dance"},
            {"track_name": "Dawn Chorus", "artist_name": "Thom Yorke"},
        ],
    },
    "The Storm Chaser": {
        "moods": ["kinetic adrenaline", "electric tension", "unrelenting drive"],
        "genres": ["electronic", "industrial rock", "drum and bass", "hard rap"],
        "candidates": [
            {"track_name": "Genesis", "artist_name": "Justice"},
            {"track_name": "Breathe", "artist_name": "The Prodigy"},
            {"track_name": "Killing in the Name", "artist_name": "Rage Against the Machine"},
            {"track_name": "Strobe", "artist_name": "deadmau5"},
            {"track_name": "Black Skinhead", "artist_name": "Kanye West"},
            {"track_name": "Archangel", "artist_name": "Burial"},
            {"track_name": "Bangarang", "artist_name": "Skrillex"},
            {"track_name": "Hysteria", "artist_name": "Muse"},
            {"track_name": "Teardrop", "artist_name": "Massive Attack"},
            {"track_name": "M.A.A.D City", "artist_name": "Kendrick Lamar"},
            {"track_name": "Midnight City", "artist_name": "M83"},
            {"track_name": "The Less I Know The Better", "artist_name": "Tame Impala"},
            {"track_name": "Block Rockin' Beats", "artist_name": "The Chemical Brothers"},
            {"track_name": "Chop Suey!", "artist_name": "System Of A Down"},
        ],
    },
    "The Midnight Drifter": {
        "moods": ["nocturnal wandering", "bittersweet haze", "introspective drift"],
        "genres": ["indie", "shoegaze", "dream pop", "trip-hop"],
        "candidates": [
            {"track_name": "Space Song", "artist_name": "Beach House"},
            {"track_name": "When You Sleep", "artist_name": "my bloody valentine"},
            {"track_name": "Glory Box", "artist_name": "Portishead"},
            {"track_name": "Motion Picture Soundtrack", "artist_name": "Radiohead"},
            {"track_name": "Apocalypse", "artist_name": "Cigarettes After Sex"},
            {"track_name": "Myth", "artist_name": "Beach House"},
            {"track_name": "Chamber of Reflection", "artist_name": "Mac DeMarco"},
            {"track_name": "Fade Into You", "artist_name": "Mazzy Star"},
            {"track_name": "Nightcall", "artist_name": "Kavinsky"},
            {"track_name": "505", "artist_name": "Arctic Monkeys"},
            {"track_name": "Slowdive", "artist_name": "Alison"},
            {"track_name": "Intro", "artist_name": "The xx"},
            {"track_name": "All I Need", "artist_name": "Radiohead"},
            {"track_name": "Resonance", "artist_name": "HOME"},
        ],
    },
    "The Eternal Optimist": {
        "moods": ["sunlit euphoria", "warm groove", "joyful movement"],
        "genres": ["latin pop", "afrobeats", "nu-disco", "funk"],
        "candidates": [
            {"track_name": "Get Lucky", "artist_name": "Daft Punk"},
            {"track_name": "Essence", "artist_name": "Wizkid"},
            {"track_name": "Dakiti", "artist_name": "Bad Bunny"},
            {"track_name": "September", "artist_name": "Earth, Wind & Fire"},
            {"track_name": "Levitating", "artist_name": "Dua Lipa"},
            {"track_name": "Last Last", "artist_name": "Burna Boy"},
            {"track_name": "Treasure", "artist_name": "Bruno Mars"},
            {"track_name": "Vivir Mi Vida", "artist_name": "Marc Anthony"},
            {"track_name": "Electric Feel", "artist_name": "MGMT"},
            {"track_name": "Sun Models", "artist_name": "ODESZA"},
            {"track_name": "Calm Down", "artist_name": "Rema"},
            {"track_name": "Feel It Still", "artist_name": "Portugal. The Man"},
            {"track_name": "Lovely Day", "artist_name": "Bill Withers"},
            {"track_name": "La Bicicleta", "artist_name": "Carlos Vives"},
        ],
    },
    "The Cartographer": {
        "moods": ["curious exploration", "cross-cultural balance", "harmonic discovery"],
        "genres": ["world fusion", "nu-jazz", "art pop", "progressive electronic"],
        "candidates": [
            {"track_name": "Time", "artist_name": "Khruangbin"},
            {"track_name": "Redbone", "artist_name": "Childish Gambino"},
            {"track_name": "Truth", "artist_name": "Kamasi Washington"},
            {"track_name": "Tadow", "artist_name": "Masego"},
            {"track_name": "Nights", "artist_name": "Frank Ocean"},
            {"track_name": "Chan Chan", "artist_name": "Buena Vista Social Club"},
            {"track_name": "Crystallized", "artist_name": "The xx"},
            {"track_name": "Cirrus", "artist_name": "Bonobo"},
            {"track_name": "So What", "artist_name": "Miles Davis"},
            {"track_name": "Kun Faya Kun", "artist_name": "A.R. Rahman"},
            {"track_name": "Bitter Sweet Symphony", "artist_name": "The Verve"},
            {"track_name": "Riders on the Storm", "artist_name": "The Doors"},
            {"track_name": "Kothbiro", "artist_name": "Ayub Ogada"},
            {"track_name": "Experience", "artist_name": "Ludovico Einaudi"},
        ],
    },
    "The Quiet Storm": {
        "moods": ["gentle solace", "raw acoustic intimacy", "cathartic stillness"],
        "genres": ["indie folk", "singer-songwriter", "chamber pop", "acoustic blues"],
        "candidates": [
            {"track_name": "Skinny Love", "artist_name": "Bon Iver"},
            {"track_name": "Holocene", "artist_name": "Bon Iver"},
            {"track_name": "The Night We Met", "artist_name": "Lord Huron"},
            {"track_name": "Between the Bars", "artist_name": "Elliott Smith"},
            {"track_name": "Fast Car", "artist_name": "Tracy Chapman"},
            {"track_name": "Mystery of Love", "artist_name": "Sufjan Stevens"},
            {"track_name": "Bloom", "artist_name": "The Paper Kites"},
            {"track_name": "Hallelujah", "artist_name": "Jeff Buckley"},
            {"track_name": "River", "artist_name": "Leon Bridges"},
            {"track_name": "Landslide", "artist_name": "Fleetwood Mac"},
            {"track_name": "Motion Sickness", "artist_name": "Phoebe Bridgers"},
            {"track_name": "Liability", "artist_name": "Lorde"},
            {"track_name": "Pink Moon", "artist_name": "Nick Drake"},
            {"track_name": "Cherry Wine", "artist_name": "Hozier"},
        ],
    },
    "The Wordsmith": {
        "moods": ["lyrical storytelling", "rhythmic cadence", "poetic grit"],
        "genres": ["hip-hop", "conscious rap", "neo-soul", "spoken word"],
        "candidates": [
            {"track_name": "Alright", "artist_name": "Kendrick Lamar"},
            {"track_name": "N.Y. State of Mind", "artist_name": "Nas"},
            {"track_name": "Doomsday", "artist_name": "MF DOOM"},
            {"track_name": "Ms. Jackson", "artist_name": "OutKast"},
            {"track_name": "Electric Relaxation", "artist_name": "A Tribe Called Quest"},
            {"track_name": "Self Care", "artist_name": "Mac Miller"},
            {"track_name": "Doo Wop (That Thing)", "artist_name": "Lauryn Hill"},
            {"track_name": "Runaway", "artist_name": "Kanye West"},
            {"track_name": "1985", "artist_name": "J. Cole"},
            {"track_name": "C.R.E.A.M.", "artist_name": "Wu-Tang Clan"},
            {"track_name": "Pyramids", "artist_name": "Frank Ocean"},
            {"track_name": "Stan", "artist_name": "Eminem"},
            {"track_name": "EARFQUAKE", "artist_name": "Tyler, The Creator"},
            {"track_name": "Ex-Factor", "artist_name": "Lauryn Hill"},
        ],
    },
}


# ── Gemini Service Implementation ─────────────────────────────────────────────

class GeminiService:
    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-2.5-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self.model = model
        self.client = None
        if _GENAI_AVAILABLE and self.api_key:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception as e:
                print(f"[gemini.init_warn] Could not initialize genai.Client: {e}")

    def analyze_psychological_answers(
        self,
        answers: List[str],
        clip_ratings: Optional[List[dict]] = None,
        user_id: Optional[str] = None,
        **kwargs,
    ) -> MusicTasteProfileResponse:
        """
        Extract a clinical Big Five (OCEAN) personality profile, 7-factor genome vector,
        and mapped Archetype from user's open reflections.
        """
        all_answers_text = "\n".join(f"Answer {i+1}: {a}" for i, a in enumerate(answers))
        user_content = f"User reflections on music habits and emotional resonance:\n{all_answers_text}"

        if clip_ratings:
            user_content += f"\n\nRated audio clip impressions: {json.dumps(clip_ratings)}"

        if self.client:
            try:
                config = types.GenerateContentConfig(
                    system_instruction=MUSIC_PSYCHOLOGIST_PROMPT,
                    temperature=0.3,
                    response_mime_type="application/json",
                    response_schema=MusicTasteProfileResponse,
                )
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=user_content,
                    config=config,
                )
                if response.text:
                    if response.text.strip() == "INVALID_INPUT":
                        raise ValueError("INVALID_INPUT")
                    parsed = json.loads(response.text)
                    return MusicTasteProfileResponse.model_validate(parsed)
            except ValueError as ve:
                if str(ve) == "INVALID_INPUT":
                    raise ve
                print(f"[gemini.analyze_error] Falling back to structured heuristic: {ve}")
            except Exception as e:
                print(f"[gemini.analyze_error] Falling back to structured heuristic: {e}")

        # Deterministic instant mock fallback (zero latency, offline/test safe)
        text_lower = " ".join(answers).lower()
        is_energetic = any(w in text_lower for w in ["fast", "energy", "hype", "dance", "beat", "party"])
        is_instrumental = any(w in text_lower for w in ["instrumental", "sound", "texture", "ambient", "words don't matter"])

        if is_instrumental:
            arch = "The Architect of Silence"
            shadow = "The Storm Chaser"
            genome = {"danceability": -1.2, "energy": -0.8, "valence": -0.6, "acousticness": 0.8, "instrumentalness": 1.8, "speechiness": -1.5, "tempo": -0.5}
        elif is_energetic:
            arch = "The Storm Chaser"
            shadow = "The Architect of Silence"
            genome = {"danceability": 1.5, "energy": 1.7, "valence": 1.1, "acousticness": -1.4, "instrumentalness": 0.2, "speechiness": 0.8, "tempo": 1.4}
        else:
            arch = "The Midnight Drifter"
            shadow = "The Eternal Optimist"
            genome = {"danceability": 0.2, "energy": 0.1, "valence": 0.3, "acousticness": 0.6, "instrumentalness": 0.4, "speechiness": 0.1, "tempo": 0.0}

        return MusicTasteProfileResponse.model_validate({
            "archetype": arch,
            "shadow_archetype": shadow,
            "psychological_analysis": {
                "openness": 0.85,
                "conscientiousness": 0.55,
                "extraversion": 0.65 if is_energetic else 0.30,
                "agreeableness": 0.70,
                "neuroticism": 0.60,
                "core_motivation": "Affective modulation and aesthetic contemplation",
                "emotional_regulation": "Utilizes harmonic textures for cognitive refocusing",
            },
            "genome": genome,
            "reasoning": f"Grounded in reflective listening patterns, mapped to {arch}.",
        })

    # Backward-compatible methods replacing local_llm.py
    def interpret_archetype(self, genome: dict, archetype: str, shadow_archetype: str) -> dict:
        if self.client:
            try:
                prompt = (
                    f"Interpret this SonicDNA listener profile.\n"
                    f"Archetype: {archetype}\nShadow Archetype: {shadow_archetype}\n"
                    f"Genome (z-scores -2 to +2): {json.dumps(genome or {})}\n"
                    "Return concise archetype_analysis, 3-5 target_moods, and 3-6 adjacent_genres."
                )
                config = types.GenerateContentConfig(
                    temperature=0.4,
                    response_mime_type="application/json",
                    response_schema=ArchetypeInterpretationResponse,
                )
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config,
                )
                if response.text:
                    parsed = json.loads(response.text)
                    validated = ArchetypeInterpretationResponse.model_validate(parsed)
                    return validated.model_dump()
            except Exception as e:
                print(f"[gemini.interpret_error] Falling back to archetype profile: {e}")

        profile = _ARCHETYPE_FALLBACK_PROFILES.get(archetype) or _ARCHETYPE_FALLBACK_PROFILES["The Cartographer"]
        return {
            "archetype_analysis": (
                f"Listener demonstrates affinity for {archetype} with secondary "
                f"{shadow_archetype} impulses."
            ),
            "target_moods": list(profile["moods"]),
            "adjacent_genres": list(profile["genres"]),
        }

    def generate_candidates(self, archetype: str, moods: list, genres: list, seed_tracks: list) -> list:
        if self.client:
            try:
                seed_summary = [
                    f"{t.get('name', '')} - {t.get('artist', '')}"
                    for t in (seed_tracks or [])[:8]
                    if isinstance(t, dict)
                ]
                prompt = (
                    f"Generate 16 diverse, real, well-known or critically acclaimed song recommendations "
                    f"for a listener with SonicDNA archetype '{archetype}'.\n"
                    f"Target moods: {moods}\nTarget genres: {genres}\n"
                    f"Avoid repeating seed tracks: {seed_summary}\n"
                    "Return a JSON object with a 'candidates' list of {track_name, artist_name}."
                )
                config = types.GenerateContentConfig(
                    temperature=0.6,
                    response_mime_type="application/json",
                    response_schema=CandidateListResponse,
                )
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config,
                )
                if response.text:
                    parsed = json.loads(response.text)
                    validated = CandidateListResponse.model_validate(parsed)
                    items = [item.model_dump() for item in validated.candidates if item.track_name and item.artist_name]
                    if len(items) >= 12:
                        return items
            except Exception as e:
                print(f"[gemini.candidates_error] Falling back to curated archetype pool: {e}")

        seed_keys = {
            (str(t.get("name", "")).strip().lower(), str(t.get("artist", "")).strip().lower())
            for t in (seed_tracks or [])
            if isinstance(t, dict)
        }
        profile = _ARCHETYPE_FALLBACK_PROFILES.get(archetype) or _ARCHETYPE_FALLBACK_PROFILES["The Cartographer"]
        pool = list(profile["candidates"])

        # Supplement with genre/mood-matched tracks from other canonical archetypes if needed
        mood_genre_text = " ".join(str(x).lower() for x in (moods or []) + (genres or []))
        for other_arch, other_prof in _ARCHETYPE_FALLBACK_PROFILES.items():
            if other_arch == archetype:
                continue
            if any(g.lower() in mood_genre_text for g in other_prof["genres"]) or len(pool) < 16:
                pool.extend(other_prof["candidates"][:4])

        deduped = []
        seen = set()
        for item in pool:
            key = (item["track_name"].strip().lower(), item["artist_name"].strip().lower())
            if key in seen or key in seed_keys:
                continue
            seen.add(key)
            deduped.append(dict(item))
            if len(deduped) >= 16:
                break
        return deduped

    def generate_narrative(self, username: str, archetype: str, tracks: list, genome: dict) -> str:
        if self.client:
            try:
                sample_tracks = [
                    f"{t.get('name', t.get('track_name', ''))} by {t.get('artist', t.get('artist_name', ''))}"
                    for t in (tracks or [])[:6]
                    if isinstance(t, dict)
                ]
                prompt = (
                    f"Write a concise, evocative 2-sentence musical narrative for {username or 'the listener'} "
                    f"whose SonicDNA archetype is '{archetype}'.\n"
                    f"Sample recommended tracks: {sample_tracks}\n"
                    f"Genome highlights: {json.dumps(genome or {})}"
                )
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                )
                if response.text and response.text.strip():
                    return response.text.strip()
            except Exception as e:
                print(f"[gemini.narrative_error] Falling back to template narrative: {e}")

        profile = _ARCHETYPE_FALLBACK_PROFILES.get(archetype) or _ARCHETYPE_FALLBACK_PROFILES["The Cartographer"]
        mood_str = ", ".join(profile["moods"][:2])
        return (
            f"For {username or 'you'}, this {archetype} selection weaves {mood_str} "
            f"into a cohesive sonic arc tuned to your musical genome."
        )


# Singleton instance for application-wide use
gemini_service = GeminiService()
