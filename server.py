import wave
import asyncio
import time
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from audio.stt import transcribe
from audio.tts import _get_wake_model
from brain.intent_router import determine_intent
from main import handle_intent
from brain import conversation
import audio.tts as tts_module
import uvicorn

app = FastAPI()

print("\n[Loading OpenWakeWord ONNX Engine...]")
oww_model = _get_wake_model()
print("[Wake Word Engine Localized]\n")

SILENCE_THRESHOLD = 150
EXIT_WORDS = {"exit", "bye", "stop", "goodbye", "sleep", "shut up"}

# Global state trackers for the active websocket
terminal_state = "ASLEEP"
conversation_timeout = time.time()

async def fallback_tts_release(estimated_duration: float):
    """Failsafe timer: forces the server back to LISTENING if the Android phone fails to send TTS_DONE."""
    global terminal_state, conversation_timeout
    await asyncio.sleep(estimated_duration)
    if terminal_state == "TTS_PLAYING":
        terminal_state = "LISTENING"
        conversation_timeout = time.time()
        print("\n[Failsafe Triggered -> Active Listening]")

@app.websocket("/stt")
async def websocket_stt(websocket: WebSocket):
    await websocket.accept()
    print("\n==============================")
    print(" 📱 DUPLEX TERMINAL CONNECTED")
    print("==============================\n")
    
    global terminal_state, conversation_timeout
    
    terminal_state = "ASLEEP" 
    
    speech_buffer = bytearray()
    silent_chunks = 0
    buffer_for_oww = bytearray()
    CHUNK_BYTES = 2560 
    
    conversation_timeout = time.time()
    
    try:
        while True:
            try:
                message = await websocket.receive()
                
                # Check for Sync Flags from Android
                if "text" in message:
                    txt = message["text"]
                    if txt == "TTS_DONE" and terminal_state == "TTS_PLAYING":
                        terminal_state = "LISTENING"
                        conversation_timeout = time.time()
                        print("\n[Jarvis done speaking -> Active Listening]")
                    elif txt == "END_OF_SPEECH":
                        pass 
                    continue
                    
                if "bytes" not in message:
                    continue
                    
                data = message["bytes"]
                
                # OWW buffer for ASLEEP and TTS_PLAYING
                if terminal_state in ["ASLEEP", "TTS_PLAYING"]:
                    buffer_for_oww.extend(data)
                    while len(buffer_for_oww) >= CHUNK_BYTES:
                        chunk = buffer_for_oww[:CHUNK_BYTES]
                        buffer_for_oww = buffer_for_oww[CHUNK_BYTES:]
                        
                        audio_data = np.frombuffer(chunk, dtype=np.int16)
                        prediction = oww_model.predict(audio_data)
                        
                        for mdl in prediction.keys():
                            if prediction[mdl] > 0.6:
                                if terminal_state == "TTS_PLAYING":
                                    print("\n⚡ [JARVIS INTERRUPTED over WiFi!]")
                                    await websocket.send_text("STOP_TTS")
                                else:
                                    print("\n⚡ [Wake Word Detected!]")
                                    
                                terminal_state = "LISTENING"
                                conversation_timeout = time.time()
                                speech_buffer.clear()
                                silent_chunks = 0
                                buffer_for_oww.clear()
                                await websocket.send_text("Yes?")
                                break
                                
                elif terminal_state == "LISTENING":
                    audio_data = np.frombuffer(data, dtype=np.int16)
                    rms = np.sqrt(np.mean(np.square(audio_data.astype(np.float32))))
                    
                    if rms > SILENCE_THRESHOLD:
                        print("[Speech envelope started]")
                        terminal_state = "RECORDING"
                        speech_buffer.clear()
                        speech_buffer.extend(data)
                        silent_chunks = 0
                        
                    elif time.time() - conversation_timeout > 10.0:
                        print("[Conversation timed out -> Sleeping]")
                        terminal_state = "ASLEEP"
                        await websocket.send_text("Going to sleep.")
                        
                elif terminal_state == "RECORDING":
                    speech_buffer.extend(data)
                    
                    audio_data = np.frombuffer(data, dtype=np.int16)
                    rms = np.sqrt(np.mean(np.square(audio_data.astype(np.float32))))
                    
                    if rms > SILENCE_THRESHOLD:
                        silent_chunks = 0
                    else:
                        silent_chunks += 1
                        
                    # End of sentence (Silence tracked)
                    if silent_chunks > 50:
                        print(f"[Sentence finished. Processing...]")
                        terminal_state = "TTS_PLAYING" 
                        buffer_for_oww.clear()
                        
                        wav_path = "ws_temp.wav"
                        with wave.open(wav_path, "wb") as w:
                            w.setnchannels(1)
                            w.setsampwidth(2)
                            w.setframerate(16000)
                            w.writeframes(speech_buffer)
                            
                        speech_buffer.clear()
                        
                        text = await asyncio.to_thread(transcribe, wav_path)
                        
                        if text and len(text.strip()) > 1:
                            print(f"[WebSocket] Heard: {text}")
                            
                            lower_text = text.lower().strip().rstrip(".!?")
                            if any(word in lower_text.split() for word in EXIT_WORDS):
                                await websocket.send_text("Going to sleep, sir.")
                                conversation.clear()
                                terminal_state = "ASLEEP"
                                continue
                                
                            conversation.add_user_message(text)
                            
                            intent, payload = await asyncio.to_thread(determine_intent, text)
                            print(f"[Routed]: {intent} -> {payload}")
                            
                            response_texts = []
                            def ws_speak(spoken_text):
                                print(f"Jarvis: {spoken_text}")
                                response_texts.append(spoken_text)
                                
                            tts_module.set_ws_callback(ws_speak)
                            
                            try:
                                await asyncio.to_thread(handle_intent, intent, payload, text)
                            except Exception as e:
                                print(f"Error handling intent: {e}")
                                response_texts.append("I encountered an internal error.")
                            finally:
                                tts_module.set_ws_callback(None)
                                
                            final_response = " ".join(response_texts).strip()
                            if final_response:
                                await websocket.send_text(final_response)
                                # Start the native failsafe so Jarvis naturally listens after speaking
                                est_sec = (len(final_response) / 15.0) + 1.0
                                asyncio.create_task(fallback_tts_release(est_sec))
                        else:
                            terminal_state = "LISTENING"
                            conversation_timeout = time.time()
                            
            except asyncio.TimeoutError:
                continue
            except RuntimeError as e:
                print(f"[WebSocket] 💔 Underlying Protocol Crashed: {e}")
                break
                
    except WebSocketDisconnect:
        print("[WebSocket] ❌ Terminal Disconnected.")

if __name__ == "__main__":
    print("==================================================")
    print(" JARVIS DUPLEX SERVER (PORT 8000)")
    print(" Listening on edge-cloud relay...")
    print("==================================================")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
