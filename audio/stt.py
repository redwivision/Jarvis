import subprocess
import pyaudio
import time
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHISPER_PATH = os.path.join(BASE_DIR, "whisper.cpp", "build", "bin", "whisper-cli")
MODEL_PATH = os.path.join(BASE_DIR, "whisper.cpp", "models", "ggml-base.en.bin")

def record_audio(filename="temp.wav", max_seconds=10, silence_timeout=1.5):
    """
    Records audio from the mic until silence is detected.
    """
    FORMAT = pyaudio.paInt16
    CHANNELS = 1
    RATE = 16000
    CHUNK = 1024

    audio = pyaudio.PyAudio()
    
    print("\n[Listening...]")
    stream = audio.open(format=FORMAT, channels=CHANNELS,
                        rate=RATE, input=True,
                        frames_per_buffer=CHUNK)
    
    frames = []
    silent_chunks = 0
    # Threshold for background silence (lowered to 120 for normal speech accuracy)
    silence_threshold = 120 
    
    import numpy as np
    from audio import tts as tts_module
    
    started_speaking = False
    
    for _ in range(0, int(RATE / CHUNK * max_seconds)):
        data = stream.read(CHUNK, exception_on_overflow=False)
        
        if tts_module.IS_SPEAKING:
            data = b'\x00' * CHUNK
            
        frames.append(data)
        
        audio_data = np.frombuffer(data, dtype=np.int16)
        rms = np.sqrt(np.mean(np.square(audio_data.astype(np.float32))))
        
        if rms > silence_threshold:
            started_speaking = True
            silent_chunks = 0
        else:
            silent_chunks += 1
            
        # If they haven't spoken yet, give them up to 5 seconds to start
        if not started_speaking:
            if silent_chunks > (RATE / CHUNK * 5.0):
                break
        else:
            # If they started speaking, apply the fast 1.5s cutoff
            if silent_chunks > (RATE / CHUNK * silence_timeout):
                break
        
    print("[Done recording]")
    
    stream.stop_stream()
    stream.close()
    audio.terminate()
    
    # Needs to be saved in the directory where the script is executed
    import os
    import wave
    full_path = os.path.abspath(filename)
    
    waveFile = wave.open(full_path, 'wb')
    waveFile.setnchannels(CHANNELS)
    waveFile.setsampwidth(audio.get_sample_size(FORMAT))
    waveFile.setframerate(RATE)
    waveFile.writeframes(b''.join(frames))
    waveFile.close()
    
    return full_path

def transcribe(audio_file):
    """
    Transcribes the audio file using whisper.cpp
    """
    # -nt: no timestamps, -m: model, -f: file
    # We use -nt to just output pure text without tags
    cmd = [
        WHISPER_PATH, 
        "-m", MODEL_PATH, 
        "-f", audio_file, 
        "-nt"
    ]
    
    start = time.time()
    try:
        # Suppress stderr to hide whisper loading logs
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        # Process output (last lines usually contain the transcription)
        text = result.stdout.strip()
        # Whisper.cpp prints a lot of blank spaces or brackets; clean it up
        lines = [line.strip() for line in text.split('\n') if line.strip() and not line.startswith('[')]
        cleaned_text = ' '.join(lines)
    except subprocess.CalledProcessError as e:
        print("Whisper STT failed:", e)
        cleaned_text = ""
        
    print(f"[STT Latency: {time.time() - start:.2f}s]")
    return cleaned_text

if __name__ == "__main__":
    file_path = record_audio(record_seconds=3)
    text = transcribe(file_path)
    print(f"You said: {text}")
