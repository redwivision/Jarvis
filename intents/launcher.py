import os
from audio.tts import speak

def handle_open(payload):
    """
    Opens applications or websites natively on macOS.
    """
    app_name = payload.lower().replace("open", "").strip().rstrip(".!? \n")
    if not app_name:
        speak("What app do you want me to open?")
        return
        
    speak(f"Opening {app_name}.")
    
    # Check if it's a website suffix
    if app_name.endswith(".com") or app_name.endswith(".org") or "http" in app_name:
        os.system(f'open "https://{app_name}"')
    else:
        # MacOS open application
        result = os.system(f'open -a "{app_name}"')
        if result != 0:
            speak(f"I couldn't find an application named {app_name}.")
