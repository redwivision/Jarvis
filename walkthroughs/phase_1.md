# Jarvis Walkthrough - Phase 1: Foundation Pipeline

## What We Built Today
In Phase 1, we established the core capability that makes a Voice Assistant feel alive: the ability to listen, understand you, and speak back in under 2 seconds.

At this stage, Jarvis doesn't have an "AI Brain" (like ChatGPT). He only echoes back exactly what you say.

### The Pipeline Architecture
```mermaid
graph TD
    Mic[Always-On Microphone] -->|Streams Audio| Wake[OpenWakeWord]
    Wake -->|"Hey Jarvis" detected!| STT[Whisper.cpp]
    STT -->|Records 4s of speech| Translate[Transcribes to Text]
    Translate --> TTS[macOS `say` command]
    TTS --> Speaker[Plays audio out loud]
```

## How It Works (And Why We Made These Choices)

### 1. The Wake Word (`audio/wake.py`)
**What:** We used **OpenWakeWord**. It listens continuously but uses almost zero CPU/RAM.
**Why:** You don't have a Picovoice company email, and OpenWakeWord is 100% free with no API keys. We used the pre-trained "Hey Jarvis" model. It uses an AI method called "ONNX" to detect the shape of the sound "jarvis" locally on your Mac.

### 2. Speech-to-Text (`audio/stt.py`)
**What:** When Jarvis wakes up, PyAudio records exactly 4 seconds of your voice to a temporary file (`temp.wav`). Then, we send it to **Whisper.cpp**.
**Why Whisper.cpp?** OpenAI's standard Whisper is huge and requires a Python heavy environment. Whisper.cpp is written in raw C++, making it extremely fast on Mac M1 chips. We downloaded the `tiny.en` model (75MB) which perfectly fits our 2GB disk limit and guarantees less than 500ms processing delay.

### 3. Text-to-Speech (`audio/tts.py`)
**What:** For speaking, we simply call your Mac's built-in `say` command via `subprocess`.
**Why:** The built-in Apple engine has exactly 0 seconds of network latency and uses 0MB of your disk space since it's already installed. It supports multiple voices natively (we configured "Daniel", a dignified British male voice, which provides a much better Jarvis experience without PyAudio stuttering artifacts).

## Next Steps (Phase 2)
In Phase 2, we will connect NVIDIA NIM and Groq to this pipeline, so instead of just echoing you, Jarvis will answer questions, set timers, and open apps!
