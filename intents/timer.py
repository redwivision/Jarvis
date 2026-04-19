import os
import time
import threading
import re
from audio.tts import speak

def handle_timer(payload):
    """
    Sets an async timer on MacOS based on spoken payload.
    """
    match = re.search(r'(\d+)', payload)
    if not match:
        speak("I couldn't catch the number of minutes for the timer.")
        return
        
    minutes = int(match.group(1))
    if minutes <= 0:
        speak("Timers must be at least 1 minute.")
        return
        
    speak(f"Timer set for {minutes} minutes.")
    
    def timer_thread():
        time.sleep(minutes * 60)
        speak(f"Sir, your {minutes} minute timer is up.")
        os.system("afplay /System/Library/Sounds/Glass.aiff")
        
    threading.Thread(target=timer_thread, daemon=True).start()
