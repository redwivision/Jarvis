# Jarvis Voice Assistant

Jarvis is a lightning-fast, fully local, multi-turn AI voice assistant built for macOS. It acts as a conversational partner, a memory vault, a real-time web searcher, and a highly advanced asynchronous **Study Engine** (similar to NotebookLM).

*The phone supporting version isn’t ready yet so we suggest using the CLI version*

## 🚀 Features

- **Local Wake Word:** Always-on listening using OpenWakeWord ("Hey Jarvis", 0% CPU).
- **📱 Android Terminal:** Turn your phone into an always-on Jarvis node with native Jetpack Compose support.
- **Always-On Duplex:** Continuous 16kHz audio streaming over WiFi with server-side silence detection.
- **Fast Transcription:** Whisper.cpp handles STT locally in <500ms.
- **Native macOS/Android TTS:** Zero-latency voice via macOS "Daniel" or native Android TTS on your phone.
- **Interruptible Speech:** Say "Hey Jarvis" mid-sentence to instantly stop Jarvis and issue a new command.
- **Study Engine:** Gemini 2.5 Flash background ingestion for huge PDF textbooks.
- **Morning Briefing:** Full daily sync (weather, notes, notifications) via "Good morning" command.

---

## 🎙️ Voice Commands Guide

Jarvis uses an intelligent Llama 3.1 LLM router to understand your intent, so you don't have to speak perfectly like a robot. Just speak naturally!

### 1. The Study Engine (NotebookLM)
The *Study Engine* uses Gemini 2.5 Flash to read huge textbooks and process study materials asynchronously in the background.

*Ensure your target PDF is in your `Downloads`, `Desktop`, or `Documents` folder first.*

* **Creating Notebooks:**
  * *"Jarvis, create a notebook from Grade 9 Biology."*
* **Listing Notebooks:**
  * *"List my notebooks."*
* **Asking Questions (Q&A):**
  * *"Jarvis, how many units are in the biology notebook?"*
  * *"What does chapter 4 of Biology say about cells?"*
* **Generating Quizzes:**
  * *"Quiz me on Biology."* -> Prints the quiz to terminal and reads the first question.
* **Creating Flashcards:**
  * *"Make flashcards for Grade 9 Biology."*
* **Generating Summaries & Mind Maps:**
  * *"Summarize unit 4 of biology for me."*
  * *"Create a mindmap for biology."*

### 2. Conversational Memory
Jarvis remembers things you tell him (saved to a local SQLite database) and recalls them naturally.
* **Remembering (Create):** 
  * *"Jarvis, remember that my favorite color is Red."*
  * *"Take a note: Raymond Reddington is 65 years old."*
* **Recalling (Read):**
  * *"Who is Raymond Reddington?"*
  * *"Did I tell you my favorite color?"*
* **Updating:**
  * *"Change the note about my favorite color to say it's Blue."*
  * *"Update my note about Raymond to 63 years old."*
* **Deleting:**
  * *"Delete the note about my favorite color."*
  * *"Delete all my notes."*

### 3. Timers
Jarvis can set simple countdown operations.
* *"Set a timer for 10 minutes."*
* *"Start a 2 hour timer."*

### 4. Explanations
Explain mode forces Jarvis to give concise, structured definitions.
* *"Explain quantum physics to me like I'm five."*

### 5. Web Search
Jarvis can search the web in real-time for current information. Results are cached for 24 hours.
* *"Jarvis, search for the latest SpaceX launch."*
* *"Look up the score of the Chelsea game."*
* *"What's the current price of Bitcoin?"*

### 6. Morning Briefing
Say good morning and Jarvis will deliver a smooth briefing: weather, your saved notes, and any pending background notifications.
* *"Good morning Jarvis."*
* *"Brief me."*

### 7. Sleep Command
Put Jarvis back into listening mode (stops recording audio until next wake-word).
* *"Goodbye Jarvis."*
* *"Stop."*
* *"Go to sleep."*

---

## ⚙️ Setup & Architecture

### Environment Configuration
Ensure your API keys are set in `config.py`.
- `NVIDIA_NIM_KEY` and `GROQ_API_KEY` handle the fast, sub-second intent routing and conversation responses.
- `GEMINI_API_KEY` handles the heavy 2-million context window tasks for the Study Engine.

### Running Jarvis (Local Mac Mode)
```bash
source venv/bin/activate
python3 main.py
```

### Running Jarvis (Android Terminal Mode)
1. **Start the Brain:**
```bash
python3 server.py
```
2. **Connect the App:** Open the `JarvisTerminal` app on your Android device and tap the Arc Reactor to SYNC over WiFi.

*Ensure your phone and Mac are on the same local network.*
