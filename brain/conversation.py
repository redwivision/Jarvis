"""
Manages in-memory multi-turn conversation history for Jarvis.
Keeps the last N exchanges so the LLM has context of the ongoing conversation.
Resets when Jarvis goes to sleep.
"""

MAX_HISTORY = 10  # Keep last 10 messages (5 user + 5 assistant turns)

_history = []

def add_user_message(text):
    """Record what the user said."""
    _history.append({"role": "user", "content": text})
    _trim()

def add_assistant_message(text):
    """Record what Jarvis said."""
    _history.append({"role": "assistant", "content": text})
    _trim()

def get_history():
    """Return the current conversation history as a list of message dicts."""
    return list(_history)

def clear():
    """Clear conversation history (called when Jarvis goes to sleep)."""
    _history.clear()

def _trim():
    """Keep only the last MAX_HISTORY messages."""
    while len(_history) > MAX_HISTORY:
        _history.pop(0)
