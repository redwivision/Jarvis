# Jarvis Walkthrough - Phase 2: Brain + Simple Intents

## What We Built
Phase 2 gave Jarvis a real AI brain and the ability to understand and act on commands. Unlike Phase 1 (which just echoed your words), Jarvis now thinks, remembers, and holds real conversations.

### The Pipeline Architecture
```mermaid
graph TD
    Wake["Hey Jarvis" Wake Word] --> Record[Record Speech]
    Record --> STT[Whisper.cpp STT]
    STT --> Router{LLM Intent Router}
    Router -->|EXPLAIN| Explain[Stream LLM Answer]
    Router -->|GENERAL| General[Conversational Reply]
    Router -->|TIMER| Timer[Threaded Timer]
    Router -->|OPEN| Open[macOS open command]
    Router -->|REMEMBER| Remember[Save to SQLite]
    Router -->|READ_NOTES| ReadNotes[Read from SQLite]
    Explain --> TTS[macOS say TTS]
    General --> TTS
    Timer --> TTS
    Open --> TTS
    Remember --> TTS
    ReadNotes --> TTS
```

## How It Works

### 1. The Brain (`brain/llm_client.py`)
We connected to **Groq's free API** running **Llama 3.3 70B**. The client supports both standard and **streaming** responses — streaming lets Jarvis start speaking sentence-by-sentence while the LLM is still generating, cutting perceived latency to near-zero.

### 2. Intent Router (`brain/intent_router.py`)
A fast **Llama 3.1 8B** model classifies each command into one of 6 intents (EXPLAIN, TIMER, OPEN, REMEMBER, READ_NOTES, GENERAL) and extracts the payload. This uses `temperature=0.0` for deterministic, fast routing.

### 3. Multi-Turn Conversation (`brain/conversation.py`)
An in-memory buffer keeps the last 10 messages (user + assistant turns). This history is passed to the LLM on every call, so Jarvis maintains context across the conversation. History clears when Jarvis goes to sleep.

### 4. Interruptible TTS (`audio/tts.py`)
TTS runs `say` via `subprocess.Popen` instead of `os.system`. A background thread opens its own mic and listens for the wake word during speech. If "Hey Jarvis" is detected mid-sentence, the `say` process is killed instantly and Jarvis starts listening for a new command — no need to say the wake word again.

### 5. The Intents
| Intent | File | What It Does |
|--------|------|-------------|
| **Explain** | `intents/explain.py` | Answers questions with streaming TTS + conversation history |
| **General** | `intents/explain.py` | Natural conversation fallback with full context |
| **Timer** | `intents/timer.py` | Threaded async timer with macOS sound alert |
| **Open** | `intents/launcher.py` | Opens apps via `open -a` or websites via `open` |
| **Remember** | `intents/memory.py` | Saves notes to SQLite, LLM confirms naturally |
| **Read Notes** | `intents/memory.py` | Reads notes back conversationally via LLM |

### 6. Key Design Decisions
- **Keyword-based exit detection**: Natural phrases like "Thank you, bye" work because we check if ANY exit keyword appears in the transcription, not exact match.
- **Memory injection**: SQLite notes are injected into the system prompt for EXPLAIN and GENERAL intents, so Jarvis "knows" saved facts even outside the READ_NOTES intent.
- **Echo prevention**: `IS_SPEAKING` flag zeros out mic data while TTS plays, preventing Jarvis from hearing himself.

## Next Steps (Phase 3)
Phase 3 will integrate NotebookLM for browser-automated study material creation and querying.
