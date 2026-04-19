from brain.llm_client import stream_llm_response_sentences
from audio.tts import speak
from audio import tts as tts_module
import datetime
from intents.memory import get_recent_notes_context
from brain import conversation

def handle_explain(payload, full_text=None):
    time_str = datetime.datetime.now().strftime("%I:%M %p on %A, %B %d, %Y")
    memory_ctx = get_recent_notes_context()
    sys_prompt = f"You are Jarvis, a witty and intelligent AI assistant. Current local time is {time_str}.\nFacts you know about the user:\n{memory_ctx}\n\nAnswer the user's question concisely and clearly. Keep it under 3 sentences. Be natural, not robotic."
    
    user_text = full_text or payload
    history = conversation.get_history()
    
    print("Jarvis: ", end="", flush=True)
    full_response = []
    for sentence in stream_llm_response_sentences(user_text, system_prompt=sys_prompt, history=history):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
        full_response.append(sentence)
    print()
    
    # Record what Jarvis said in conversation history
    if full_response:
        conversation.add_assistant_message(" ".join(full_response))
    
def handle_general(payload, full_text=None):
    time_str = datetime.datetime.now().strftime("%I:%M %p on %A, %B %d, %Y")
    memory_ctx = get_recent_notes_context()
    sys_prompt = f"You are Jarvis, a sharp, witty AI companion. Current local time is {time_str}.\nFacts you know about the user:\n{memory_ctx}\n\nYou are having a real conversation. Be natural, warm, and brief. Respond like a real person would — don't keep asking questions or repeating yourself. Do not use emojis."
    
    user_text = full_text or payload
    history = conversation.get_history()
    
    print("Jarvis: ", end="", flush=True)
    full_response = []
    for sentence in stream_llm_response_sentences(user_text, system_prompt=sys_prompt, history=history):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
        full_response.append(sentence)
    print()
    
    if full_response:
        conversation.add_assistant_message(" ".join(full_response))
