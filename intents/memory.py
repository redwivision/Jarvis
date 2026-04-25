import sqlite3
import os
import json
import re
from brain.llm_client import stream_llm_response_sentences, get_llm_response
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
    # The payload now contains the FULL user sentence, so we strip just the command prefix
    clean_note = re.sub(r'(?i)^(jarvis[,.]?\s*)?(please\s+)?(remember\s+that|remember|take\s+a\s+note[:\s]*|note\s+that)', '', payload).strip()
    
    if not clean_note:
        speak("I didn't catch what you wanted me to remember.")
        return
    
    conn = _init_db()
    c = conn.cursor()
    c.execute("INSERT INTO notes (content) VALUES (?)", (clean_note,))
    conn.commit()
    conn.close()
    
    sys_prompt = "You are Jarvis. The user just asked you to remember a note. Confirm the EXACT content in 1 short, natural sentence. Always repeat back what was saved."
    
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
    c.execute("SELECT content FROM notes ORDER BY timestamp DESC LIMIT 10")
    rows = c.fetchall()
    conn.close()
    
    if not rows:
        speak("You have no saved notes currently.")
        return
        
    notes_str = "\n".join([f"- {r[0]}" for r in rows[::-1]])
    
    # If the user asked a specific question (like "what is my favorite color?"), answer it from the notes
    sys_prompt = f"""You are Jarvis. The user is asking about their saved personal notes.
Here are ALL their notes:
{notes_str}

Answer the user's question using ONLY the information in these notes. If the answer is in the notes, state it clearly. If it's not in the notes, say you don't have that information saved.
Be natural and conversational. Max 2 sentences."""
    
    print("Jarvis: ", end="", flush=True)
    for sentence in stream_llm_response_sentences(payload, system_prompt=sys_prompt):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
    print()

def _get_all_notes():
    conn = _init_db()
    c = conn.cursor()
    c.execute("SELECT id, content FROM notes ORDER BY timestamp DESC")
    rows = c.fetchall()
    conn.close()
    return rows

def handle_delete_note(payload):
    notes = _get_all_notes()
    if not notes:
        speak("You don't have any notes to delete.")
        return
        
    # Check for "delete all" - the payload might just say "all my notes" without the word "delete"
    lower_payload = payload.lower()
    if "all" in lower_payload and ("note" in lower_payload or "delete" in lower_payload or "wipe" in lower_payload or "clear" in lower_payload):
        conn = _init_db()
        c = conn.cursor()
        c.execute("DELETE FROM notes")
        conn.commit()
        conn.close()
        speak("I have completely wiped all your saved notes.")
        return
        
    notes_str = "\n".join([f"ID {n[0]}: {n[1]}" for n in notes])
    sys_prompt = f"""
    The user wants to delete a note. 
    Available notes:
    {notes_str}
    
    User's request: {payload}
    
    Return ONLY the integer ID of the note to delete. If they said 'all', return 0. If no match is found, return -1.
    """
    response = get_llm_response(payload, system_prompt=sys_prompt, temperature=0.0)
    try:
        note_id = int(re.search(r'-?\d+', response).group())
        if note_id == -1:
            speak("I couldn't figure out which note you wanted to delete.")
            return
        
        conn = _init_db()
        c = conn.cursor()
        if note_id == 0:
            c.execute("DELETE FROM notes")
        else:
            c.execute("DELETE FROM notes WHERE id=?", (note_id,))
        conn.commit()
        conn.close()
        speak("Consider it done. That note has been deleted." if note_id != 0 else "All notes have been wiped.")
    except Exception as e:
        print(f"[Delete Error] {e}")
        speak("I ran into an issue deleting the note.")

def handle_update_note(payload):
    notes = _get_all_notes()
    if not notes:
        speak("You don't have any notes to update.")
        return
        
    notes_str = "\n".join([f"ID {n[0]}: {n[1]}" for n in notes])
    sys_prompt = f"""
    The user wants to update a note.
    Available notes:
    {notes_str}
    
    User's request: {payload}
    
    Identify which note they want to update and determine the exact new content based on their edit request.
    
    Return raw JSON only: {{"id": INTEGER_ID, "new_content": "The accurate updated note text"}}
    If you cannot figure out which note, return {{"id": -1, "new_content": ""}}
    """
    response = get_llm_response(payload, system_prompt=sys_prompt, temperature=0.0)
    try:
        clean_json = response.replace("```json", "").replace("```", "").strip()
        data = json.loads(clean_json)
        note_id = int(data.get("id", -1))
        new_content = data.get("new_content", "")
        
        if note_id == -1:
            speak("I wasn't sure which note you wanted to update.")
            return
            
        conn = _init_db()
        c = conn.cursor()
        c.execute("UPDATE notes SET content=? WHERE id=?", (new_content, note_id))
        conn.commit()
        conn.close()
        speak("I have updated that note for you.")
    except Exception as e:
        print(f"[Update Error] {e}")
        speak("I encountered an error trying to update the note.")
