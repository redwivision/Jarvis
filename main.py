import os
import time
from audio.wake import wait_for_wake_word
from audio.stt import record_audio, transcribe
from audio.tts import speak
from audio import tts as tts_module
from brain.intent_router import determine_intent
from brain import conversation
from intents.timer import handle_timer
from intents.launcher import handle_open
from intents.memory import handle_remember, handle_read_notes, handle_update_note, handle_delete_note
from intents.explain import handle_explain, handle_general
from intents.notebooklm import handle_notebook
from intents.search import handle_search
from intents.briefing import handle_briefing
from intents.movie import handle_movie_search
from intents.watchlist import handle_watchlist

EXIT_WORDS = {"exit", "bye", "stop", "goodbye", "sleep", "shut up"}

def main():
    print("="*50)
    print(" JARVIS VOICE ASSISTANT - PHASE 6")
    print("="*50)
    
    awake = False
    
    while True:
        # --- Wake word gate ---
        if not awake:
            if wait_for_wake_word():
                awake = True
                speak("Yes?")
        
        if awake:
            wav_file = record_audio(filename="temp.wav")
            print("[Translating speech...]")
            text = transcribe(wav_file)
            
            if text and len(text.strip()) > 1:
                print(f"[Captured]: {text}")
                
                lower_text = text.lower().strip().rstrip(".!?")
                
                # Keyword-based exit: if ANY exit word appears in the phrase
                if any(word in lower_text.split() for word in EXIT_WORDS):
                    speak("Going to sleep, sir.")
                    conversation.clear()
                    awake = False
                    continue
                
                # Record user message in conversation history
                conversation.add_user_message(text)
                
                # Fast route via LLM
                intent, payload = determine_intent(text)
                print(f"[Routed Intent]: {intent} | [Payload]: {payload}")
                
                if intent == "TIMER":
                    handle_timer(payload)
                elif intent == "OPEN":
                    handle_open(payload)
                elif intent == "REMEMBER":
                    handle_remember(payload)
                elif intent == "READ_NOTES":
                    handle_read_notes(payload)
                elif intent == "UPDATE_NOTE":
                    handle_update_note(payload)
                elif intent == "DELETE_NOTE":
                    handle_delete_note(payload)
                elif intent == "NOTEBOOK":
                    handle_notebook(payload, full_text=text)
                elif intent == "SEARCH":
                    handle_search(payload, full_text=text)
                elif intent == "MORNING_BRIEFING":
                    handle_briefing(payload, full_text=text)
                elif intent == "FIND_MOVIE":
                    handle_movie_search(payload, full_text=text)
                elif intent == "WATCHLIST":
                    handle_watchlist(payload, full_text=text)
                elif intent == "EXPLAIN":
                    handle_explain(payload, full_text=text)
                else:
                    handle_general(payload, full_text=text)
                
                # --- Interrupt handling ---
                if tts_module.INTERRUPTED:
                    print("[System] Interrupted! Listening for new command...")
                    tts_module.reset_interrupt()
                    # Skip wake word — user already said "Hey Jarvis" to interrupt
                    continue
                    
            else:
                speak("I didn't catch that. Going back to sleep.")
                awake = False
            print("\n[System Ready for next command...]\n")

if __name__ == "__main__":
    main()
