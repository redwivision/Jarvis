"""
Intelligent Movie Finder for Jarvis.
Uses the TMDB API with LLM-powered intent interpretation to handle
conversational, blurry movie requests like:
  - "I just finished Invincible and I'm bored"
  - "Find me a peak show, not anime"
  - "What's trending right now?"
  - "Tell me about the movie Inception"
"""

import urllib.request
import urllib.parse
import json
import ssl
import random
import sys
import os
from audio.tts import speak
from audio import tts as tts_module
from brain.llm_client import stream_llm_response_sentences, get_llm_response
from brain import conversation

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import config
    TMDB_API_KEY = getattr(config, "TMDB_API_KEY", None)
except ImportError:
    TMDB_API_KEY = None

# TMDB Genre ID mapping
GENRE_MAP = {
    "action": 28, "adventure": 12, "animation": 16, "comedy": 35,
    "crime": 80, "documentary": 99, "drama": 18, "family": 10751,
    "fantasy": 14, "history": 36, "horror": 27, "music": 10402,
    "mystery": 9648, "romance": 10749, "sci-fi": 878, "science fiction": 878,
    "thriller": 53, "war": 10752, "western": 37
}

TV_GENRE_MAP = {
    "action": 10759, "adventure": 10759, "animation": 16, "comedy": 35,
    "crime": 80, "documentary": 99, "drama": 18, "family": 10751,
    "mystery": 9648, "sci-fi": 10765, "science fiction": 10765,
    "war": 10768, "western": 37, "reality": 10764, "soap": 10766
}


def _get_ssl_ctx():
    try:
        return ssl._create_unverified_context()
    except AttributeError:
        return None


def _tmdb_request(endpoint, params=None):
    """Generic TMDB API caller."""
    if not TMDB_API_KEY:
        return None
    ctx = _get_ssl_ctx()
    base = f"https://api.themoviedb.org/3/{endpoint}"
    params = params or {}
    params["api_key"] = TMDB_API_KEY
    params["language"] = "en-US"
    query_str = urllib.parse.urlencode(params)
    url = f"{base}?{query_str}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"})
        with urllib.request.urlopen(req, timeout=8, context=ctx) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        print(f"[TMDB Error] {e}")
        return None


def _search_title(query):
    """Search for a specific movie or TV show by name."""
    data = _tmdb_request("search/multi", {"query": query, "include_adult": "false"})
    if not data:
        return None
    results = [r for r in data.get("results", []) if r.get("media_type") in ("movie", "tv")]
    if not results:
        return None
    best = results[0]
    return _format_result(best)


def _get_trending(media_type="all"):
    """Get what's trending this week."""
    data = _tmdb_request(f"trending/{media_type}/week")
    if not data or not data.get("results"):
        return None
    # Pick top 3
    top = data["results"][:3]
    return [_format_result(r) for r in top]


def _discover(media_type="movie", genre_ids=None, exclude_animation=False):
    """Discover movies/shows by genre, rating, etc."""
    endpoint = f"discover/{media_type}"
    params = {
        "sort_by": "vote_average.desc",
        "vote_count.gte": "200",
        "page": str(random.randint(1, 3))  # randomize for variety
    }
    if genre_ids:
        params["with_genres"] = ",".join(str(g) for g in genre_ids)
    if exclude_animation:
        # Exclude animation genre (16)
        params["without_genres"] = "16"
    data = _tmdb_request(endpoint, params)
    if not data or not data.get("results"):
        return None
    picks = random.sample(data["results"][:10], min(3, len(data["results"][:10])))
    return [_format_result(r, force_type=media_type) for r in picks]


def _get_recommendations(title_query):
    """Find similar shows/movies based on a title."""
    # First, search for the title to get its ID and type
    data = _tmdb_request("search/multi", {"query": title_query, "include_adult": "false"})
    if not data or not data.get("results"):
        return None
    source = None
    for r in data["results"]:
        if r.get("media_type") in ("movie", "tv"):
            source = r
            break
    if not source:
        return None
    media_type = source["media_type"]
    tmdb_id = source["id"]
    rec_data = _tmdb_request(f"{media_type}/{tmdb_id}/recommendations")
    if not rec_data or not rec_data.get("results"):
        return None
    recs = rec_data["results"][:5]
    return {
        "source": _format_result(source),
        "recommendations": [_format_result(r, force_type=media_type) for r in recs]
    }


def _get_free_providers(tmdb_id, media_type="movie"):
    """Fetch free/ad-supported streaming providers in the US."""
    data = _tmdb_request(f"{media_type}/{tmdb_id}/watch/providers")
    if not data or not data.get("results"):
        return []
    
    us_data = data["results"].get("US", {})
    free_services = set()
    
    for key in ["free", "ads"]:
        for provider in us_data.get(key, []):
            free_services.add(provider.get("provider_name"))
            
    return list(free_services)

def _format_result(r, force_type=None):
    """Format a single TMDB result into a clean dict, including free providers."""
    media_type = force_type or r.get("media_type", "movie")
    tmdb_id = r.get("id")
    providers = _get_free_providers(tmdb_id, media_type) if tmdb_id else []
    
    return {
        "title": r.get("title") or r.get("name"),
        "type": media_type,
        "year": (r.get("release_date") or r.get("first_air_date") or "")[:4],
        "rating": r.get("vote_average", "N/A"),
        "overview": r.get("overview", "No description available."),
        "free_streaming_on": providers
    }


def _interpret_request(user_text):
    """
    Uses the LLM to interpret a blurry movie request and return 
    structured JSON with action, genres, media_type, and reference_title.
    """
    sys_prompt = """You are a movie request interpreter. Given a user's natural language request about movies or TV shows, extract their intent into structured JSON.

Return ONLY raw JSON with these fields:
{
  "action": "SEARCH" | "RECOMMEND" | "DISCOVER" | "TRENDING",
  "title": "exact title to search if action is SEARCH, or the show they finished if RECOMMEND",
  "media_type": "movie" | "tv" | "any",
  "genres": ["action", "drama", etc.] or [],
  "exclude_animation": true or false,
  "mood": "brief description of what they want"
}

RULES:
- If user mentions a specific title they want info about → SEARCH
- If user says they "just finished" or "loved" something and want similar → RECOMMEND
- If user wants suggestions by genre/mood (e.g. "find me a peak show") → DISCOVER
- If user asks what's popular/trending/hot right now → TRENDING
- "peak" means highly rated, critically acclaimed
- "not anime" or "real show" means exclude_animation = true, media_type = "tv"
- If they say "random" or just want something good, use DISCOVER with broad genres
"""
    response = get_llm_response(user_text, system_prompt=sys_prompt, temperature=0.0)
    try:
        clean = response.replace("```json", "").replace("```", "").strip()
        return json.loads(clean)
    except Exception as e:
        print(f"[Movie Interpreter Error] {e}")
        return {"action": "SEARCH", "title": user_text, "media_type": "any", "genres": [], "exclude_animation": False, "mood": ""}


def handle_movie_search(payload, full_text=None):
    """The main conversational movie handler."""
    user_text = full_text or payload

    if not TMDB_API_KEY:
        speak("Sir, you haven't added your T M D B API key to the config file yet.")
        return

    # Use LLM to interpret what the user actually wants
    intent = _interpret_request(user_text)
    action = intent.get("action", "SEARCH")
    title = intent.get("title", "")
    media_type = intent.get("media_type", "any")
    genres = intent.get("genres", [])
    exclude_anim = intent.get("exclude_animation", False)
    mood = intent.get("mood", "")

    print(f"[Movie Engine] Action: {action} | Title: {title} | Type: {media_type} | Genres: {genres} | No-Anime: {exclude_anim}")

    results_text = ""

    if action == "SEARCH" and title:
        speak("Let me look that up.")
        result = _search_title(title)
        if result:
            results_text = f"FOUND: {json.dumps(result, indent=2)}"
        else:
            results_text = "NO_RESULTS"

    elif action == "RECOMMEND" and title:
        speak(f"Let me find shows similar to {title}.")
        rec_data = _get_recommendations(title)
        if rec_data and rec_data["recommendations"]:
            results_text = f"SIMILAR TO {rec_data['source']['title']}:\n{json.dumps(rec_data['recommendations'], indent=2)}"
        else:
            results_text = "NO_RESULTS"

    elif action == "DISCOVER":
        speak("Let me find something great for you.")
        # Map genre strings to IDs
        m_type = "tv" if media_type == "tv" else "movie"
        genre_map = TV_GENRE_MAP if m_type == "tv" else GENRE_MAP
        genre_ids = [genre_map[g.lower()] for g in genres if g.lower() in genre_map]
        discoveries = _discover(m_type, genre_ids if genre_ids else None, exclude_anim)
        if discoveries:
            results_text = f"DISCOVERED ({m_type}):\n{json.dumps(discoveries, indent=2)}"
        else:
            results_text = "NO_RESULTS"

    elif action == "TRENDING":
        speak("Let me check what's hot right now.")
        m = "all"
        if media_type == "tv":
            m = "tv"
        elif media_type == "movie":
            m = "movie"
        trending = _get_trending(m)
        if trending:
            results_text = f"TRENDING:\n{json.dumps(trending, indent=2)}"
        else:
            results_text = "NO_RESULTS"

    else:
        speak("Let me see what I can find.")
        result = _search_title(user_text)
        if result:
            results_text = f"FOUND: {json.dumps(result, indent=2)}"
        else:
            results_text = "NO_RESULTS"

    # Now let the LLM deliver the results conversationally
    if results_text == "NO_RESULTS":
        speak("I couldn't find anything matching that. Could you be more specific about what you're looking for?")
        return

    sys_prompt = f"""You are Jarvis, a sharp, witty, and culturally aware personal assistant who LOVES movies and TV shows.

The user said: "{user_text}"
Their mood/preference: {mood}

Here is the data from TMDB:
{results_text}

RULES:
- Deliver the results like a friend who genuinely cares about what they watch. Be enthusiastic but not cheesy.
- If recommending multiple options, give a brief, punchy 1-liner for each (title, year, why it's great). Mention where it streams for free if available!
- If it's a single movie/show lookup, give a natural summary covering the vibe, rating, and plot. Explicitly highlight where to watch it for free (if free_streaming_on exists). If not, don't mention streaming.
- NEVER read JSON keys, ratings as "8.5 out of 10" is fine.
- NEVER list source numbers or be robotic.
- If the shows are similar to something they just finished, acknowledge that connection.
- Keep it concise — this will be spoken aloud. Max 5 sentences total."""

    history = conversation.get_history()

    print("Jarvis: ", end="", flush=True)
    full_response = []
    for sentence in stream_llm_response_sentences(user_text, system_prompt=sys_prompt, history=history):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
        full_response.append(sentence)
    print()

    if full_response:
        conversation.add_assistant_message(" ".join(full_response))
