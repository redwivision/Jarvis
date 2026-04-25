import json
from brain.llm_client import get_llm_response
from brain import conversation

def determine_intent(text):
    """
    Given the user's transcribed speech, determines the intent and extracts the necessary payload.
    """
    history = conversation.get_history()
    # Serialize a quick string for the prompt
    history_str = "None"
    if history:
        history_str = "\\n".join([f"{msg['role'].capitalize()}: {msg['content']}" for msg in history[-4:]])
        
    sys_prompt = f"""
    You are a fast intent classifier. Determine the intent of the user's speech.
    - EXPLAIN: User asks a factual question, wants an explanation, or facts about a GENERAL topic (not about their personal notes).
    - TIMER: User wants to set a timer.
    - OPEN: User wants to open a macOS app or website.
    - REMEMBER: User wants to save or remember a personal note or fact.
    - READ_NOTES: User asks about something they previously told you to remember, OR asks you to recall/read their personal notes. Examples: "What is my favorite color?", "Did I tell you about X?", "Read my notes."
    - UPDATE_NOTE: User wants to change, edit, or update a previously saved note.
    - DELETE_NOTE: User wants to remove or delete a saved note.
    - NOTEBOOK: User wants to create a notebook, summarize study material, generate a quiz, flashcards, or mind map. Any study-related request.
    - SEARCH: User wants to look up real-time information, current events, weather details, prices, scores, or anything that requires web search. Examples: "Search for latest SpaceX launch", "What's the score of the game?", "Look up Python 3.13 release date."
    - MORNING_BRIEFING: User says a morning/day greeting like "Good morning Jarvis", "Morning", "Brief me", or asks for a daily briefing/update.
    - WATCHLIST: User wants to add a movie/show to their list, read their list, remove something, or says they watched something on their list and didn't like it. Examples: "Add Frieren to my watchlist", "What is on my list?", "I hated Invincible, take it off my list and find a new one."
    - FIND_MOVIE: User asks to search for, or get information about, a movie, TV show, anime, or asks what is trending/popular in entertainment. Examples: "Tell me about the movie Inception", "Find me a peak anime", "What is the most popular TV show this year?", "What's trending right now to watch?"
    - GENERAL: Conversational greeting or unclassified.
    
    IMPORTANT RULES:
    - If the user mentions "my" + a personal fact ("my favorite color", "my name", "my age"), it is almost always READ_NOTES, NOT EXPLAIN.
    - For REMEMBER, UPDATE_NOTE, and DELETE_NOTE intents, the payload MUST be the user's COMPLETE original sentence so no details are lost.
    - If the user uses a pronoun ("what is that?", "what was the second option?", "who directed it?"), use the CONVERSATION HISTORY below to figure out what they are referring to. In your exported payload, REWRITE their text to be unambiguous (e.g. if they say "what is that" referring to "The CW", your payload should be "The CW").
    - For other intents, extract just the key topic as payload, rewritten clearly based on context if necessary.
    
    RECENT CONVERSATION HISTORY (Use this to resolve ambiguous pronouns!):
    {history_str}
    
    Reply ONLY with a raw JSON object:
    {{"intent": "INTENT_NAME", "payload": "see rules above"}}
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
