# Jarvis Voice Assistant — Master Plan
**JAF Project | Single-User | M1 Mac + Android**

---

## 🎯 What Jarvis Is
A personal, always-on voice assistant that runs on your M1 Mac and Android phone.
- Says "Jarvis" to wake it up from anywhere
- Understands natural speech, thinks with a free LLM, speaks back
- Integrates with YOUR projects (theONE, NotebookLM)
- Works on Mac (primary brain) and Android (standalone when Mac is off)

---

## 📐 Constraints
| Spec | Value |
|---|---|
| Hardware | M1 MacBook Pro (8GB RAM, **6GB free disk**) |
| Latency | <2s end-to-end |
| Wake quality | 20/20 detections, 0 false positives |
| Cost | **Free forever** (no paid APIs) |
| Max disk | 2GB total |
| Users | Single user only |

---

## 🛠 Tech Stack
```
CORE:
├── Wake:    OpenWakeWord (free, no account) OR Porcupine free tier
├── STT:     Whisper.cpp tiny.en [75MB] → Fallback: Vosk [50MB]
├── LLM:     NVIDIA NIM (free) → Groq Llama3 (free) → local Phi-3 mini [2GB]
├── TTS:     macOS built-in `say` [0MB] → Fallback: Piper [100MB]
├── Memory:  SQLite [1MB]
└── Infra:   Python asyncio

ANDROID:
├── Mode A (Mac nearby on WiFi): Android = mic/speaker terminal → Mac processes
└── Mode B (Mac off/away):       Android → cloud APIs (NIM/Groq) directly
```

---

## 🎙 Commands
| # | Command | Notes |
|---|---|---|
| 1 | **"Jarvis explain [anything]"** | General explanations, any topic |
| 2 | **"Jarvis create notebook from [PDF]"** | Custom Study Engine (summaries, quizzes, flashcards, mindmaps, Q&A) |
| 3 | **"Jarvis set timer [X] minutes"** | Simple utility |
| 4 | **"Jarvis open [app/website]"** | Opens on Mac |
| 5 | **"Jarvis remember [note]"** | Saves to SQLite memory |
| 6 | **"Jarvis what is my [fact]?"** | Recalls personal notes |
| 7 | **"Jarvis update/delete [note]"** | Full CRUD on saved notes |
| 8 | **"Jarvis search [query]"** | Web search for real-time info |
| 9 | **"Good morning Jarvis"** | Daily briefing (weather, notes, notifications) |
| 10 | **"Jarvis find movie [name]"** | Conversational TMDB movie search |

**v2 (future, not now):**
- Camera integration (see + describe what's in front of you)

---

## 📁 File Structure
```
voice-assistant/
├── main.py               # Main loop + pipeline
├── config.py             # API keys, model selection
├── audio/
│   ├── wake.py           # OpenWakeWord detection + notification queue
│   ├── stt.py            # Whisper.cpp
│   └── tts.py            # macOS say (Daniel voice)
├── brain/
│   ├── llm_client.py     # NIM → Groq cascade
│   ├── intent_router.py  # LLM-based intent classification
│   ├── conversation.py   # Multi-turn conversation history
│   ├── study_engine.py   # PDF extraction, Gemini 2.5 Flash study AI
│   └── async_jobs.py     # Background thread queue + notifications
├── intents/
│   ├── explain.py        # General explanation via LLM
│   ├── notebooklm.py     # Study commands (quiz, summary, flashcards, Q&A)
│   ├── timer.py          # System timer
│   ├── launcher.py       # Open app/website
│   ├── memory.py         # CRUD notes (SQLite)
│   └── movie.py          # TMDB Movie searching
├── notebooks/            # Stored study notebooks (JSON)
├── walkthroughs/         # Phase-by-phase docs
└── README.md             # Full command guide
```

---

## 🏗 Phases

### Phase 1 — Foundation: Wake → Listen → Speak
> Mac only. The full voice pipeline with no AI brain yet. Just echo back what you said.
- Wake word detection (OpenWakeWord "hey jarvis") 
- Record audio after wake
- STT with Whisper.cpp tiny.en
- Echo response via macOS `say`
- **Pass 20/20 wake test**

### Phase 2 — Brain + Simple Intents
> LLM connected. Timer, Open, Remember, Read Notes, Explain all working.
- Connect NVIDIA NIM / Groq
- Intent router (maps speech → correct handler)
- Explain anything
- Set timer
- Open app/website
- Remember note + Read notes (SQLite)

### Phase 3 — Custom Study Engine (NotebookLM Clone) ✅
> Built our own study engine instead of browser automation. PDF extraction via PyMuPDF, TOC-aware chapter detection, LLM-powered summaries/quizzes/flashcards/mindmaps.

### Phase 4 — Async Architecture + Gemini + Memory CRUD ✅
> Upgraded study AI to Gemini 2.5 Flash (1M+ token context). Built async job queue so heavy tasks run in background threads. Added full CRUD for notes (create, read, update, delete). Added NIM fallback for API reliability.

### Phase 5 — Web Search + Morning Briefing ✅
> DuckDuckGo web search integration and a multi-fallback morning briefing that reads weather, notes, and notifications.

### Phase 6 — Movie Finder ← NEXT
> Intelligent, conversational movie search directly within Jarvis using the TMDB API. 

### Phase 7 — Android Core Terminal (Native Kotlin)
> Building a standalone Jetpack Compose Android app that acts as a secure, fast microphone/speaker terminal for Jarvis. MVP uses Mode A (WiFi Relay) connecting to the Mac via Python WebSockets, keeping logic centralized.


---

## 🔐 Security
- API keys stored in macOS Keychain
- Audio deleted after STT (never stored)
- SQLite notes encrypted (SQLCipher)
- HTTPS only, no audio uploaded to cloud

---

## ✅ Success Criteria (Phase 1)
- [ ] 20/20 wake detections
- [ ] 0 false positives in 5 min normal speech
- [ ] <2s echo loop end-to-end
- [ ] Works reliably on M1 Mac 8GB

---

## 📌 Process Rules (How We Work)
1. **Before every phase:** I present an implementation plan → you confirm → I code
2. **After every phase:** I write `walkthroughs/phase_X.md` — visual, plain English, explains every decision
3. **This plan.md is always kept updated** — any AI can read it and continue exactly where we left off
4. **theONE repo:** Shared by you when Phase 4 starts

---

*Last updated: Phase 5 — Complete. Web Search and Morning Briefing are live. Phase 6 (TMDB Movie Finder) planning next.*