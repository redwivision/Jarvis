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

## 🎙 Commands (Your 8)
| # | Command | Notes |
|---|---|---|
| 1 | **"Jarvis explain [anything]"** | General explanations, any topic |
| 2 | **"Jarvis NotebookLM [action]"** | Create/manage study material |
| 3 | **"Jarvis find movie [name]"** | Via theONE project (repo shared when needed) |
| 4 | **"Jarvis set timer [X] minutes"** | Simple utility |
| 5 | **"Jarvis open [app/website]"** | Opens on Mac or Android |
| 6 | **"Jarvis remember [note]"** | Saves to SQLite memory |
| 7 | **"Jarvis message [person] on Instagram"** | IG automation (browser) |
| 8 | **"Jarvis read my notes from today"** | Reads back saved notes aloud |

**v2 (future, not now):**
- Camera integration (see + describe what's in front of you)

---

## 📁 File Structure
```
voice-assistant/
├── main.py               # Main async loop + pipeline
├── config.py             # API keys, model selection, fallbacks
├── audio/
│   ├── wake.py           # OpenWakeWord detection
│   ├── stt.py            # Whisper.cpp / Vosk
│   └── tts.py            # macOS say / Piper
├── brain/
│   ├── llm.py            # NIM → Groq → local cascade
│   └── intent_router.py  # Maps speech → action handler
├── intents/
│   ├── explain.py        # General explanation via LLM
│   ├── notebooklm.py     # NotebookLM browser automation
│   ├── movie.py          # theONE integration
│   ├── timer.py          # System timer
│   ├── launcher.py       # Open app/website
│   ├── memory.py         # Remember + read notes (SQLite)
│   └── instagram.py      # IG messaging automation
├── android/
│   └── client.py         # WebSocket client (WiFi mode + standalone mode)
├── walkthroughs/         # Phase-by-phase learning docs (visuals + plain English)
│   ├── phase_1.md
│   ├── phase_2.md
│   └── ...
└── tests/
    └── wake_test.py      # 20/20 wake word validation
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

### Phase 3 — NotebookLM Integration
> Browser automation to create and query NotebookLM study material.

### Phase 4 — theONE Movie Finder
> Jarvis calls your existing theONE project to find movies by voice.

### Phase 5 — Instagram Messaging
> "Jarvis message Ahmed on Instagram 'I'll be late'" → sends it.
> Browser automation via Playwright.

### Phase 6 — Android (Dual Mode)
> Android app with WiFi relay mode + standalone cloud mode.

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

*Last updated: Phase 2 — Complete. Brain + intents + multi-turn conversation + interruptible TTS working. Phase 3 planning next.*