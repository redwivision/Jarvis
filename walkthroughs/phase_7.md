# Phase 7 Walkthrough — Android Omni-Present Terminal

In this phase, we transitioned Jarvis from a single-machine terminal app into a **distributed, edge-cloud system**. We turned an Android phone into a high-performance "Sensor Node" that pipes raw audio to the Mac brain for processing.

## 🏗️ The Architecture: "Always-On Duplex"

The system uses a 24/7 binary stream to eliminate the need for Push-to-Talk (PTT).

### 1. The Android Terminal (Kotlin + Jetpack Compose)
- **Continuous Sampling:** Uses `AudioRecord` to capture 16kHz MONO PCM audio.
- **OkHttp WebSocket:** Establishes a single persistent connection. Pumps audio chunks as binary bytes instantly.
- **Heartbeat Logic:** Includes a 15-second keep-alive heartbeat to prevent the Android system from killing the network task during idle.
- **Native TTS:** Receives text strings from the Mac and uses the phone's native `TextToSpeech` engine for zero-latency playback.
- **Duplex Sync:** Uses `UtteranceProgressListener` to signal the Mac when Jarvis finishes speaking, instantly re-opening the "listening" window on the server.

### 2. The Mac Server (FastAPI + OpenWakeWord)
- **Real-time OWW:** Ingests the 16kHz binary stream and feeds it directly into the `openwakeword` ONNX model.
- **State Machine:** Manages 4 states:
  - `ASLEEP`: Monitoring stream for "Hey Jarvis".
  - `LISTENING`: Monitoring stream for the start of a user command (RMS amplitude).
  - `RECORDING`: Capturing active user speech until silence is detected.
  - `TTS_PLAYING`: Broadcasting results to phone and waiting for the "TTS_DONE" flag.
- **Native Interrupts:** Even while Jarvis is speaking, the OWW engine is still monitoring the stream. If the user says "Hey Jarvis" mid-sentence, the server sends an immediate `STOP_TTS` flag to the phone.

## 🚀 Accomplishments

- **[NATIVE APP]** Built a premium-feeling Jetpack Compose UI with an "Arc Reactor" sync button.
- **[DISTRIBUTED STT]** Zero-latency audio relay from phone to Mac.
- **[MULTIPLEXING]** Refactored `main.py` into modular intent handlers so the server and terminal can share the exact same logic.
- **[STABILITY]** Added predictive failsafes to server listening states in case of network fluctuations.

## 🧪 Verification Results

1. **Wake-Up Test:** "Hey Jarvis" from 5 meters away detected over WiFi successfully.
2. **Follow-up Test:** Successfully held a 4-turn conversation about movie recommendations without touching the phone or saying the wake word again.
3. **Interrupt Test:** Successfully silenced Jarvis mid-briefing by saying "Hey Jarvis" again.
4. **Resilience Test:** Disconnected Mac WiFi; Android App correctly identified the loss and initiated auto-reconnect loops.
