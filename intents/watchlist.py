"""
Watchlist Intent Handler for Jarvis.
Handles adding, reading, removing, and "remove and recommend" flows,
combining SQLite memory storage with TMDB movie logic.
"""

import sqlite3
import os
import json
import re
from audio.tts import speak
from audio import tts as tts_module
from brain.llm_client import stream_llm_response_sentences, get_llm_response
from brain import conversation
import sys

# Ensure config parsing for db path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import config
    DB_FILE = getattr(config, "DB_PATH", "jarvis_memory.db")
except ImportError:
    DB_FILE = "jarvis_memory.db"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, DB_FILE)

def _init_watchlist_db():
    """Initializes the dedicated Watchlist table."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS watchlist
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  title TEXT, 
                  added_at DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    return conn

def _get_watchlist():
    conn = _init_watchlist_db()
    c = conn.cursor()
    c.execute("SELECT id, title FROM watchlist ORDER BY added_at DESC")
    rows = c.fetchall()
    conn.close()
    return rows

def _add_to_watchlist(title):
    conn = _init_watchlist_db()
    c = conn.cursor()
    c.execute("INSERT INTO watchlist (title) VALUES (?)", (title,))
    conn.commit()
    conn.close()

def _remove_from_watchlist(item_id):
    conn = _init_watchlist_db()
    c = conn.cursor()
    c.execute("DELETE FROM watchlist WHERE id=?", (item_id,))
    conn.commit()
    conn.close()

def _interpret_watchlist_request(payload):
    """
    Uses LLM to figure out if the user wants to ADD, READ, REMOVE, or REMOVE_AND_REPLACE.
    """
    rows = _get_watchlist()
    list_str = "\n".join([f"ID {r[0]}: {r[1]}" for r in rows]) if rows else "(Watchlist is empty)"
    
    sys_prompt = f"""You are determining the user's intent for their personal Watchlist.
    
Current Watchlist:
{list_str}

User request: "{payload}"

ACTIONS:
- "ADD": They want to save a movie/show to watch later.
- "READ": They want to know what is currently on their watchlist.
- "REMOVE": They want to delete something from the list.
- "REMOVE_AND_REPLACE": They watched something on the list, didn't like it, and want you to remove it AND recommend a new show/movie.

Return ONLY raw JSON:
{{
   "action": "ADD" | "READ" | "REMOVE" | "REMOVE_AND_REPLACE",
   "title": "exact title of the show to add or remove",
   "item_id": integer ID from the list if removing (or -1 if not applicable)
}}"""
    
    response = get_llm_response(payload, system_prompt=sys_prompt, temperature=0.0)
    try:
        clean = response.replace("```json", "").replace("```", "").strip()
        data = json.loads(clean)
        return data.get("action", "READ"), data.get("title", ""), int(data.get("item_id", -1))
    except Exception as e:
        print(f"[Watchlist Parse Error] {e}")
        return "READ", "", -1

def handle_watchlist(payload, full_text=None):
    user_text = full_text or payload
    action, title, item_id = _interpret_watchlist_request(user_text)
    
    print(f"[Watchlist Engine] Action: {action} | Title: {title} | ID: {item_id}")
    
    if action == "ADD" and title:
        _add_to_watchlist(title)
        speak(f"Consider it done. I've added {title} to your watchlist.")
        return
        
    elif action == "READ":
        rows = _get_watchlist()
        if not rows:
            speak("Your watchlist is currently empty.")
            return
            
        list_str = ", ".join([r[1] for r in rows])
        speak(f"You have the following saved to your watchlist: {list_str}.")
        return
        
    elif action == "REMOVE" and item_id != -1:
        _remove_from_watchlist(item_id)
        speak(f"Got it. I've removed {title} from your watchlist.")
        return
        
    elif action == "REMOVE_AND_REPLACE" and item_id != -1:
        _remove_from_watchlist(item_id)
        speak(f"I've removed {title} from your list. Let me find you something much better to watch.")
        
        # Proxy straight over to the Movie engine!
        from intents.movie import handle_movie_search
        # We craft a payload that guarantees the Movie engine hits the RECOMMEND mode
        fake_payload = f"I just finished {title} and I hated it, find me something way better but similar"
        handle_movie_search(fake_payload)
        return
        
    else:
        speak("I wasn't quite sure which show you meant in your watchlist. Could you clarify?")
