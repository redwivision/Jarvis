import sys
import os
from openai import OpenAI

# Ensure we can import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

try:
    nim_key = config.NVIDIA_NIM_KEY
except AttributeError:
    nim_key = "your_nim_key_here"
    
try:
    groq_key = config.GROQ_API_KEY
except AttributeError:
    groq_key = "your_groq_key_here"

nim_client = OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=nim_key
) if nim_key != "your_nim_key_here" else None

groq_client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=groq_key
) if groq_key != "your_groq_key_here" else None

def get_llm_response(prompt, system_prompt="You are Jarvis, a concise and brilliant AI assistant.", temperature=0.7):
    """
    Sends a query to the primary LLM (NIM) or fallback (Groq) and returns the text response.
    """
    # Decide which client to use
    client = nim_client if getattr(config, "PRIMARY_LLM", "nim") == "nim" and nim_client else groq_client
    model = getattr(config, "NIM_MODEL", "meta/llama-3.1-70b-instruct") if client == nim_client else getattr(config, "GROQ_MODEL", "llama-3.1-70b-versatile")
    
    if not client:
        return "System error: No LLM API keys provided in config.py."
    
    try:
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            temperature=temperature,
            max_tokens=256
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        print(f"[LLM Error] {e}")
        return "I'm having trouble connecting to my brain right now."

def stream_llm_response_sentences(prompt, system_prompt="You are Jarvis.", temperature=0.7, history=None):
    """
    Streams the LLM response and yields chunked sentences as they are generated.
    Accepts optional conversation history for multi-turn context.
    """
    client = nim_client if getattr(config, "PRIMARY_LLM", "nim") == "nim" and nim_client else groq_client
    model = getattr(config, "NIM_MODEL", "meta/llama-3.1-70b-instruct") if client == nim_client else getattr(config, "GROQ_MODEL", "llama-3.1-70b-versatile")
    
    if not client:
        yield "System error: No LLM API keys provided."
        return

    # Build messages: system → history → current user message
    messages = [{"role": "system", "content": system_prompt}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": prompt})

    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=256,
            stream=True
        )
        
        sentence = ""
        for chunk in response:
            if chunk.choices and len(chunk.choices) > 0:
                text = chunk.choices[0].delta.content or ""
                sentence += text
                
                # Check for sentence-ending punctuation
                if any(punct in text for punct in ['.', '!', '?', '\n']):
                    clean_sentence = sentence.strip()
                    if clean_sentence:
                        yield clean_sentence
                    sentence = ""
                    
        # Yield any remaining text
        if sentence.strip():
            yield sentence.strip()
            
    except Exception as e:
        print(f"[LLM Streaming Error] {e}")
        yield "I'm having trouble thinking right now."

