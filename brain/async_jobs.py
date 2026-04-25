"""
Asynchronous Job Queue for Jarvis.
Manages long-running background tasks (like textbook analysis via Gemini)
so the main wake word loop is not blocked. Places results in a notification queue.
"""

import queue
import threading

notification_queue = queue.Queue()

def submit_study_job(func, *args, **kwargs):
    """
    Submits a background task. The function should return a string (the text to speak).
    When finished, the result is placed in the notification queue for wake.py to read.
    """
    def worker():
        try:
            result_speech = func(*args, **kwargs)
            if result_speech:
                notification_queue.put(result_speech)
        except Exception as e:
            print(f"[Async Job Error] {e}")
            notification_queue.put("I'm sorry, sir. The background study task encountered an error.")
            
    threading.Thread(target=worker, daemon=True).start()
