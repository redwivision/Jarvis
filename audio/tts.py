import os
import time
import threading
import subprocess
import numpy as np
import pyaudio
from openwakeword.model import Model

IS_SPEAKING = False
INTERRUPTED = False
_interrupt_thread = None
_tts_process = None
_ws_callback = None

def set_ws_callback(callback):
    """Sets a global callback to reroute TTS text (used by WebSocket Server)."""
    global _ws_callback
    _ws_callback = callback

def _get_wake_model():
    """Load the wake word model for interrupt detection (reuses the safe copy)."""
    safe_model_path = "/tmp/hey_jarvis_safe.onnx"
    if not os.path.exists(safe_model_path):
        import openwakeword.utils
        import shutil
        openwakeword.utils.download_models(model_names=["hey_jarvis_v0.1.onnx"])
        model_paths = openwakeword.get_pretrained_model_paths(inference_framework="onnx")
        jarvis_src = next(p for p in model_paths if "hey_jarvis" in p)
        shutil.copy(jarvis_src, safe_model_path)
    return Model(wakeword_models=[safe_model_path], inference_framework="onnx")

def _interrupt_listener():
    """Background thread: listens for 'Hey Jarvis' during TTS and kills the say process if heard."""
    global INTERRUPTED, _tts_process
    
    FORMAT = pyaudio.paInt16
    CHANNELS = 1
    RATE = 16000
    CHUNK = 1280
    
    try:
        oww_model = _get_wake_model()
        audio = pyaudio.PyAudio()
        mic = audio.open(format=FORMAT, channels=CHANNELS,
                         rate=RATE, input=True, frames_per_buffer=CHUNK)
        
        while IS_SPEAKING and not INTERRUPTED:
            audio_data = np.frombuffer(
                mic.read(CHUNK, exception_on_overflow=False), dtype=np.int16
            )
            prediction = oww_model.predict(audio_data)
            for mdl in prediction.keys():
                if prediction[mdl] > 0.6:
                    print("\n⚡ [INTERRUPTED] Wake word detected mid-speech!")
                    INTERRUPTED = True
                    # Instantly kill the TTS speech command
                    if _tts_process and _tts_process.poll() is None:
                        _tts_process.kill()
                    break
        
        mic.stop_stream()
        mic.close()
        audio.terminate()
    except Exception as e:
        print(f"[Interrupt Listener Error] {e}")

def stop_speaking():
    """Stop the current speech immediately."""
    global INTERRUPTED, _tts_process
    INTERRUPTED = True
    if _tts_process and _tts_process.poll() is None:
        _tts_process.kill()

def speak(text, print_text=True):
    """
    Speaks text out loud using macOS built-in TTS.
    Uses 'Daniel' (British Male) for a cleaner, distinguished sound.
    Interruptible via background listener.
    """
    global IS_SPEAKING, INTERRUPTED, _interrupt_thread, _tts_process
    
    if not text or INTERRUPTED:
        return
        
    if print_text:
        print(f"Jarvis: {text}")
        
    # If the WebSocket server has claimed the audio engine, route text to the phone instead
    if _ws_callback:
        _ws_callback(text)
        return
        
    IS_SPEAKING = True
    
    # Ensure the interrupt listener is running
    if _interrupt_thread is None or not _interrupt_thread.is_alive():
        _interrupt_thread = threading.Thread(target=_interrupt_listener, daemon=True)
        _interrupt_thread.start()

    try:
        # Use Daniel (British voice) — much better than Samantha
        _tts_process = subprocess.Popen(["say", "-v", "Daniel", text])
        _tts_process.wait()
    except Exception as e:
        print(f"[TTS Error] {e}")
    finally:
        if not INTERRUPTED:
            # Wait a tiny bit for room acoustics to decay so the mic doesn't catch echoes
            time.sleep(0.5)
            
    IS_SPEAKING = False

def reset_interrupt():
    """Reset the interrupt flag. Called by main.py after handling an interrupt."""
    global INTERRUPTED
    INTERRUPTED = False

if __name__ == "__main__":
    speak("TTS system restored. I am using the Daniel voice.")
