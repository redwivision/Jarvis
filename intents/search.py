"""
Web Search Intent Handler for Jarvis.
Uses DuckDuckGo for free, API-key-free web search with SQLite caching.
Runs SYNCHRONOUSLY (blocks voice loop) since users expect immediate answers.
"""

import sqlite3
import os
import time
import json
from audio.tts import speak
from audio import tts as tts_module
from brain.llm_client import stream_llm_response_sentences
from brain import conversation

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DB = os.path.join(BASE_DIR, "search_cache.db")
CACHE_TTL = 86400  # 24 hours in seconds

def _init_cache():
    conn = sqlite3.connect(CACHE_DB)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS search_cache
                 (query TEXT PRIMARY KEY,
                  results TEXT,
                  timestamp REAL)''')
    conn.commit()
    return conn

def _get_cached(query):
    conn = _init_cache()
    c = conn.cursor()
    c.execute("SELECT results, timestamp FROM search_cache WHERE query=?", (query.lower().strip(),))
    row = c.fetchone()
    conn.close()
    if row and (time.time() - row[1]) < CACHE_TTL:
        return json.loads(row[0])
    return None

def _set_cache(query, results):
    conn = _init_cache()
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO search_cache (query, results, timestamp) VALUES (?, ?, ?)",
              (query.lower().strip(), json.dumps(results), time.time()))
    conn.commit()
    conn.close()

def _search_web(query, max_results=3):
    """Search DuckDuckGo and return top results. Falls back gracefully."""
    # Check cache first
    cached = _get_cached(query)
    if cached:
        print("[Search] Cache hit!")
        return cached
    
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        
        snippets = []
        for r in results:
            snippets.append({
                "title": r.get("title", ""),
                "body": r.get("body", ""),
                "url": r.get("href", "")
            })
        
        if snippets:
            _set_cache(query, snippets)
        return snippets
        
    except Exception as e:
        print(f"[Search Error] {e}")
        return None


def handle_search(payload, full_text=None):
    """Synchronous web search — blocks voice loop until answer is delivered."""
    query = full_text or payload
    # Strip common prefixes
    for prefix in ["search for", "search", "look up", "google", "find out"]:
        if query.lower().startswith(prefix):
            query = query[len(prefix):].strip()
            break
    
    speak("Let me search that for you.")
    
    results = _search_web(query)
    
    if results:
        # Build context from search results
        context_parts = []
        for i, r in enumerate(results, 1):
            context_parts.append(f"Source {i}: {r['title']}\n{r['body']}")
        search_context = "\n\n".join(context_parts)
        
        sys_prompt = f"""You are Jarvis, a brilliant AI assistant delivering web search results.

SEARCH RESULTS:
{search_context}

RULES:
- Answer the user's question primarily using the search results above.
- If the search results are insufficient, you may supplement with your own knowledge, but say "From what I know..." to distinguish.
- Be concise and conversational (max 3-4 sentences). This will be spoken aloud.
- Do NOT read URLs or source numbers aloud.
- Do NOT say "according to search result 1" — just state the facts naturally."""

        history = conversation.get_history()
        
        print("Jarvis: ", end="", flush=True)
        full_response = []
        for sentence in stream_llm_response_sentences(query, system_prompt=sys_prompt, history=history):
            if tts_module.INTERRUPTED:
                break
            print(sentence + " ", end="", flush=True)
            speak(sentence, print_text=False)
            full_response.append(sentence)
        print()
        
        if full_response:
            conversation.add_assistant_message(" ".join(full_response))
    else:
        # DuckDuckGo failed — fall back to LLM's own knowledge with disclaimer
        sys_prompt = """You are Jarvis. You tried to search the web but couldn't connect. 
Answer the user's question from your own knowledge, but preface with a brief note that you couldn't check the web. 
Be concise (max 3 sentences)."""
        
        print("Jarvis: ", end="", flush=True)
        full_response = []
        for sentence in stream_llm_response_sentences(query, system_prompt=sys_prompt):
            if tts_module.INTERRUPTED:
                break
            print(sentence + " ", end="", flush=True)
            speak(sentence, print_text=False)
            full_response.append(sentence)
        print()
        
        if full_response:
            conversation.add_assistant_message(" ".join(full_response))
