"""
Morning Briefing Handler for Jarvis.
Triggered by "Good morning Jarvis" or similar greetings.
Delivers: weather + saved notes + pending notifications in one smooth monologue.
"""

import os
import json
import datetime
import urllib.request
import urllib.parse
import ssl
from audio.tts import speak
from audio import tts as tts_module
from brain.llm_client import stream_llm_response_sentences
from brain import conversation
from brain.async_jobs import notification_queue
from intents.memory import get_recent_notes_context

# Weather cache file — stores last successful fetch
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEATHER_CACHE = os.path.join(BASE_DIR, "weather_cache.json")

def _get_ssl_context():
    try:
        return ssl._create_unverified_context()
    except AttributeError:
        return None

def _fetch_weather(city="Addis Ababa"):
    """
    Multi-fallback weather fetcher:
    1. wttr.in (simple, free)
    2. Open-Meteo (free, no API key)
    3. Offline cached (last successful response)
    """
    ctx = _get_ssl_context()
    
    # Attempt 1: wttr.in
    try:
        encoded_city = urllib.parse.quote(city)
        url = f"https://wttr.in/{encoded_city}?format=j1"
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"})
        with urllib.request.urlopen(req, timeout=5, context=ctx) as resp:
            data = json.loads(resp.read().decode())
            current = data["current_condition"][0]
            weather = {
                "temp_c": current["temp_C"],
                "feels_like": current["FeelsLikeC"],
                "desc": current["weatherDesc"][0]["value"],
                "humidity": current["humidity"],
                "city": city,
                "source": "wttr.in"
            }
            _cache_weather(weather)
            return weather
    except Exception as e:
        print(f"[Weather] wttr.in failed: {e}")
    
    # Attempt 2: Open-Meteo (Addis Ababa coordinates: 9.02, 38.75)
    try:
        url = "https://api.open-meteo.com/v1/forecast?latitude=9.02&longitude=38.75&current_weather=true"
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"})
        with urllib.request.urlopen(req, timeout=5, context=ctx) as resp:
            data = json.loads(resp.read().decode())
            current = data["current_weather"]
            weather = {
                "temp_c": str(current["temperature"]),
                "feels_like": "N/A",
                "desc": _wmo_code_to_text(current.get("weathercode", 0)),
                "humidity": "N/A",
                "city": city,
                "source": "Open-Meteo"
            }
            _cache_weather(weather)
            return weather
    except Exception as e:
        print(f"[Weather] Open-Meteo failed: {e}")
    
    # Attempt 3: Offline cache
    return _load_cached_weather()


def _wmo_code_to_text(code):
    """Convert WMO weather code to human-readable text."""
    codes = {
        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
        45: "Foggy", 48: "Depositing rime fog",
        51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
        61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
        71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
        80: "Slight rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
        95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail"
    }
    return codes.get(code, "Unknown conditions")


def _cache_weather(weather):
    try:
        weather["cached_at"] = datetime.datetime.now().isoformat()
        with open(WEATHER_CACHE, "w") as f:
            json.dump(weather, f)
    except Exception:
        pass


def _load_cached_weather():
    try:
        if os.path.exists(WEATHER_CACHE):
            with open(WEATHER_CACHE) as f:
                data = json.load(f)
                data["source"] = "cached (offline)"
                return data
    except Exception:
        pass
    return None


def handle_briefing(payload, full_text=None):
    """Deliver a morning briefing: weather + notes + notifications."""
    time_str = datetime.datetime.now().strftime("%I:%M %p on %A, %B %d, %Y")
    
    # 1. Fetch weather
    weather = _fetch_weather()
    if weather:
        weather_text = f"Weather in {weather['city']}: {weather['temp_c']}°C, {weather['desc']}."
        if weather["feels_like"] != "N/A":
            weather_text += f" Feels like {weather['feels_like']}°C."
        if weather.get("source") == "cached (offline)":
            weather_text += " (Note: this is from the last check, I couldn't reach the weather service right now.)"
    else:
        weather_text = "I couldn't fetch the weather right now."
    
    # 2. Get saved notes
    notes = get_recent_notes_context()
    
    # 3. Check pending notifications
    pending = []
    while not notification_queue.empty():
        try:
            pending.append(notification_queue.get_nowait())
        except Exception:
            break
    
    notifications_text = ""
    if pending:
        notifications_text = f"You also have {len(pending)} pending notification(s): " + "; ".join(pending[:3])
    
    # Build the briefing prompt
    sys_prompt = f"""You are Jarvis, delivering a smooth morning briefing. Current time: {time_str}.

DATA TO INCLUDE:
- Weather: {weather_text}
- User's saved notes: {notes}
- Pending notifications: {notifications_text if notifications_text else "None."}

RULES:
- Start with a warm, time-appropriate greeting (Good morning/afternoon/evening based on time).
- Deliver the weather naturally (not robotically). 
- Mention any important notes briefly.
- Mention pending notifications if any.
- Keep the entire briefing under 5-6 sentences. This will be spoken aloud.
- Sound like a premium personal assistant, not a weather app."""

    print("Jarvis: ", end="", flush=True)
    full_response = []
    for sentence in stream_llm_response_sentences("Give me my morning briefing.", system_prompt=sys_prompt):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
        full_response.append(sentence)
    print()
    
    if full_response:
        conversation.add_assistant_message(" ".join(full_response))
