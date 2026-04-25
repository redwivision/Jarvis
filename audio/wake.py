import pyaudio
import numpy as np
from openwakeword.model import Model

def wait_for_wake_word():
    """
    Blocks until the wake word 'hey jarvis' is detected.
    Using 'hey jarvis' as it is officially pre-trained for OpenWakeWord.
    """
    FORMAT = pyaudio.paInt16
    CHANNELS = 1
    RATE = 16000
    CHUNK = 1280

    import openwakeword
    import openwakeword.utils
    import shutil
    import os
    
    print("[SYSTEM] Loading OpenWakeWord model...")
    
    # Official download command ensures the files aren't corrupted LFS Pointers
    openwakeword.utils.download_models(model_names=["hey_jarvis_v0.1.onnx"])
    
    model_paths = openwakeword.get_pretrained_model_paths(inference_framework="onnx")
    jarvis_model_src = next(p for p in model_paths if "hey_jarvis" in p)
    
    # Workaround: ONNX C++ bug breaks when project paths have trailing spaces
    safe_model_path = "/tmp/hey_jarvis_safe.onnx"
    
    shutil.copy(jarvis_model_src, safe_model_path)
    
    # Initialize the model with the safe absolute path
    owwModel = Model(wakeword_models=[safe_model_path], inference_framework="onnx")
    
    audio = pyaudio.PyAudio()
    mic_stream = audio.open(format=FORMAT, channels=CHANNELS,
                            rate=RATE, input=True, frames_per_buffer=CHUNK)

    print("\n[SYSTEM] Listening for wake word ('Hey Jarvis')...")

    while True:
        # Check notifications FIRST before grabbing mic data
        from brain.async_jobs import notification_queue
        if not notification_queue.empty():
            msg = notification_queue.get()
            
            # pause mic, play notification cleanly
            mic_stream.stop_stream()
            mic_stream.close()
            audio.terminate()
            
            print(f"\n[Notification] {msg}")
            from audio.tts import speak
            speak("Sir, " + msg)
            
            print("\n[SYSTEM] Resuming listening for wake word ('Hey Jarvis')...")
            # re-open audio
            audio = pyaudio.PyAudio()
            mic_stream = audio.open(format=FORMAT, channels=CHANNELS, rate=RATE, input=True, frames_per_buffer=CHUNK)
            continue
            
        # Get audio
        audio_data = np.frombuffer(mic_stream.read(CHUNK, exception_on_overflow=False), dtype=np.int16)

        # Feed to openWakeWord model
        prediction = owwModel.predict(audio_data)

        # prediction is a dict: {'hey_jarvis': 0.05}
        for mdl in prediction.keys():
            if prediction[mdl] > 0.6:  # Threshold
                print(f"\n⚡ [WAKE WORD DETECTED] Score: {prediction[mdl]:.2f}")
                mic_stream.stop_stream()
                mic_stream.close()
                audio.terminate()
                return True

if __name__ == "__main__":
    wait_for_wake_word()
    print("Done!")
