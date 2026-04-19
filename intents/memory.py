import sqlite3
import os
from brain.llm_client import stream_llm_response_sentences
from audio.tts import speak
from audio import tts as tts_module
import sys

# Ensure config parsing
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import config
    DB_FILE = getattr(config, "DB_PATH", "jarvis_memory.db")
except ImportError:
    DB_FILE = "jarvis_memory.db"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, DB_FILE)

def _init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS notes
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  content TEXT, 
                  timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    return conn

def get_recent_notes_context():
    """Fetches the 5 most recent notes for contextual injection into the LLM."""
    conn = _init_db()
    c = conn.cursor()
    c.execute("SELECT content FROM notes ORDER BY timestamp DESC LIMIT 5")
    rows = c.fetchall()
    conn.close()
    if not rows:
        return "No recent notes."
    return "\n".join([f"- {r[0]}" for r in rows[::-1]])

def handle_remember(payload):
    clean_note = payload.lower().replace("remember that", "").replace("remember", "").strip()
    
    conn = _init_db()
    c = conn.cursor()
    c.execute("INSERT INTO notes (content) VALUES (?)", (clean_note,))
    conn.commit()
    conn.close()
    
    sys_prompt = "You are Jarvis. The user just asked you to remember a note. Confirm it in 1 short, natural, conversational sentence."
    
    print("Jarvis: ", end="", flush=True)
    for sentence in stream_llm_response_sentences(f"I just saved this note: {clean_note}", system_prompt=sys_prompt):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
    print()

def handle_read_notes(payload):
    conn = _init_db()
    c = conn.cursor()
    # Read the 3 most recent
    c.execute("SELECT content FROM notes ORDER BY timestamp DESC LIMIT 3")
    rows = c.fetchall()
    conn.close()
    
    if not rows:
        speak("You have no saved notes currently.")
        return
        
    notes_str = "\n".join([f"- {r[0]}" for r in rows[::-1]])
    sys_prompt = "You are Jarvis. Read the user's saved notes back to them in a natural, conversational way. Do not be robotic. Max 3 sentences."
    
    print("Jarvis: ", end="", flush=True)
    for sentence in stream_llm_response_sentences(f"Please tell the user their notes:\n{notes_str}", system_prompt=sys_prompt):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
    print()

