import json
from brain.llm_client import get_llm_response

def determine_intent(text):
    """
    Given the user's transcribed speech, determines the intent and extracts the necessary payload.
    """
    sys_prompt = """
    You are a fast intent classifier. Determine the intent of the user's speech.
    - EXPLAIN: User asks a question, wants an explanation, or facts.
    - TIMER: User wants to set a timer.
    - OPEN: User wants to open a macOS app or website.
    - REMEMBER: User wants to save a note.
    - READ_NOTES: User asks to read saved notes.
    - NOTEBOOK: User wants to create a notebook, summarize study material, generate a quiz, flashcards, or mind map. Any study-related request.
    - GENERAL: Conversational greeting or unclassified.
    
    Reply ONLY with a raw JSON object:
    {"intent": "INTENT_NAME", "payload": "Extracted topic or app name. DO NOT answer the question here, just extract the subject."}
    """
    try:
        from brain.llm_client import groq_client
        if groq_client:
            response = groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": text}
                ],
                temperature=0.0,
                max_tokens=128
            ).choices[0].message.content.strip()
        else:
            response = get_llm_response(text, system_prompt=sys_prompt, temperature=0.1)
    except BaseException:
        response = get_llm_response(text, system_prompt=sys_prompt, temperature=0.1)
    
    try:
        # Cleanup if LLM returns markdown blocks
        clean_json = response.replace("```json", "").replace("```", "").strip()
        data = json.loads(clean_json)
        return data.get("intent", "GENERAL"), data.get("payload", text)
    except Exception as e:
        print(f"[Intent Router JSON Error] Could not parse LLM output: {response}")
        return "GENERAL", text
