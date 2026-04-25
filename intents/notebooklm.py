"""
NotebookLM-style voice command handlers for Jarvis.
Handles creating notebooks from PDFs and generating study content asynchronously.
"""

import os
import re
import json
from audio.tts import speak
from audio import tts as tts_module
from brain.llm_client import stream_llm_response_sentences, groq_client, get_llm_response
from brain import study_engine
from brain.async_jobs import submit_study_job


def handle_notebook(payload, full_text=""):
    text = full_text or payload
    notebooks = study_engine.list_notebooks()
    notebook_names = [nb["name"] for nb in notebooks] if notebooks else []
    
    sys_prompt = f"""
    You are a fast study assistant command parser. 
    Known user notebooks: {notebook_names}
    
    The user is asking to do something with their study notebooks.
    Watch out for STT hallucinations (e.g., "Samurai's" = "Summarize", "not books" = "notebooks", "economic stop pdf" = "Economics.pdf").
    
    Classify the ACTION as exactly one of: CREATE, SUMMARIZE, QUIZ, FLASHCARD, MINDMAP, ASK, LIST.
    - ASK is for general questions about the material (e.g. "how many units are there?", "what is mitochondria?")
    
    Extract the NOTEBOOK name (auto-correct spelling to match Known notebooks if close). If creating, extract the PDF name.
    Extract the CHAPTER if specified (e.g. "unit 4").
    Extract the original QUESTION if action is ASK.
    
    Reply ONLY with raw JSON:
    {{"action": "ACTION", "notebook": "name", "chapter": "chapter limit or null", "question": "user's question or null"}}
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
            response = get_llm_response(text, system_prompt=sys_prompt, temperature=0.0)
            
        clean_json = response.replace("```json", "").replace("```", "").strip()
        data = json.loads(clean_json)
        action = data.get("action", "SUMMARIZE")
        notebook = data.get("notebook")
        chapter = data.get("chapter")
        question = data.get("question")
    except Exception as e:
        print(f"[Study LLM Parse Error] {e}")
        action = "SUMMARIZE"
        notebook = payload
        chapter = None
        question = None
        
    print(f"\n[Study Engine] Action: {action} | Notebook: {notebook} | Chapter: {chapter}\n")
    
    if action == "CREATE":
        _handle_create_notebook(notebook or payload)
    elif action == "QUIZ":
        _handle_quiz(notebook, chapter)
    elif action == "FLASHCARD":
        _handle_flashcards(notebook, chapter)
    elif action == "MINDMAP":
        _handle_mindmap(notebook, chapter)
    elif action == "LIST":
        _handle_list_notebooks()
    elif action == "ASK":
        _handle_ask(notebook, chapter, question)
    else:
        _handle_summary(notebook, chapter)


def _handle_create_notebook(pdf_hint):
    if not pdf_hint:
        speak("What's the name of the PDF? Please try again.")
        return
        
    clean_hint = re.sub(r'(?i)\.pdf$', '', pdf_hint).strip()
    pdf_path = study_engine.find_pdf(clean_hint)
    
    if not pdf_path:
        speak(f"I couldn't find a PDF matching {clean_hint} in your system.")
        return
    
    filename = os.path.basename(pdf_path)
    speak(f"Found {filename}. Extracting content now, this will just take a moment.")
    
    def job():
        pages, toc = study_engine.extract_text_from_pdf(pdf_path)
        if not pages:
            return "The PDF appears to be empty or scanned."
            
        chapters = study_engine.detect_chapters(pages, toc)
        notebook_name = os.path.splitext(filename)[0]
        notebook_name = re.sub(r'[^\w\s-]', '', notebook_name).strip()
        
        study_engine.save_notebook(notebook_name, chapters, pdf_path)
        return f"Successfully created the study notebook for {notebook_name} with {len(chapters)} main sections."

    submit_study_job(job)


def _handle_summary(notebook_name, chapter_query):
    if not notebook_name:
        _try_with_listing("summarize")
        return
        
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"I don't have a notebook called {notebook_name}.")
        return
        
    content = study_engine.get_chapter_content(notebook, chapter_query)
    if not content:
        speak("I couldn't find that section.")
        return
        
    speak(f"Summarizing {notebook_name}. I'll let you know when it's ready.")
    
    def job():
        summary = study_engine.generate_summary(content, topic=notebook_name)
        print("\n" + "="*50 + "\n SUMMARY \n" + "="*50 + f"\n{summary}\n" + "="*50 + "\n")
        return f"Here is the summary you requested: {summary}"
        
    submit_study_job(job)


def _handle_quiz(notebook_name, chapter_query):
    if not notebook_name:
        _try_with_listing("quiz")
        return
        
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"Notebook {notebook_name} not found.")
        return
        
    content = study_engine.get_chapter_content(notebook, chapter_query)
    
    speak(f"Drafting a quiz for {notebook_name} in the background.")
    
    def job():
        quiz = study_engine.generate_quiz(content, topic=notebook_name)
        print("\n" + "="*50 + "\n QUIZ \n" + "="*50 + f"\n{quiz}\n" + "="*50 + "\n")
        
        # Give a short spoken notification, reading only the first question
        first_q = re.search(r'Q1\..*?(?=\n)', quiz)
        msg_suffix = first_q.group(0) if first_q else "Please check your terminal."
        return f"Your quiz for {notebook_name} is ready. Here is the first question: {msg_suffix}"
        
    submit_study_job(job)


def _handle_flashcards(notebook_name, chapter_query):
    if not notebook_name:
        _try_with_listing("create flashcards for")
        return
        
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"Notebook {notebook_name} not found.")
        return
        
    content = study_engine.get_chapter_content(notebook, chapter_query)
    
    speak(f"Generating flashcards for {notebook_name}.")
    
    def job():
        cards = study_engine.generate_flashcards(content, topic=notebook_name)
        print("\n" + "="*50 + "\n FLASHCARDS \n" + "="*50 + f"\n{cards}\n" + "="*50 + "\n")
        card_count = len(re.findall(r'CARD \d+|Front:', cards, re.IGNORECASE))
        return f"I've created {card_count} flashcards. They're printed in your terminal."
        
    submit_study_job(job)


def _handle_mindmap(notebook_name, chapter_query):
    if not notebook_name:
        _try_with_listing("create a mind map for")
        return
        
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"Notebook {notebook_name} not found.")
        return
        
    content = study_engine.get_chapter_content(notebook, chapter_query)
    
    speak("Building your mind map asynchronously.")
    
    def job():
        mindmap = study_engine.generate_mindmap(content, topic=notebook_name)
        print("\n" + "="*50 + "\n MIND MAP \n" + "="*50 + f"\n{mindmap}\n" + "="*50 + "\n")
        return f"Your mind map for {notebook_name} is ready and printed in the terminal."
        
    submit_study_job(job)


def _handle_ask(notebook_name, chapter_query, question):
    if not notebook_name:
        # User didn't specify notebook. Search all notebooks?
        # For simplicity, we just ask them.
        _try_with_listing("search through")
        return
        
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"I don't have a notebook called {notebook_name}.")
        return
        
    content = study_engine.get_chapter_content(notebook, chapter_query)
    
    speak(f"Looking that up in {notebook_name}. Just a second.")
    
    def job():
        answer = study_engine.generate_answer(content, question or "Provide a general overview of this material.")
        print("\n" + "="*50 + "\n ANSWER \n" + "="*50 + f"\n{answer}\n" + "="*50 + "\n")
        return answer
        
    submit_study_job(job)


def _handle_list_notebooks():
    notebooks = study_engine.list_notebooks()
    if not notebooks:
        speak("You don't have any notebooks yet.")
        return
    names = ", ".join([nb["name"] for nb in notebooks])
    sys_prompt = "You are Jarvis. List the user's available notebooks naturally."
    for sentence in stream_llm_response_sentences(f"Available notebooks: {names}", system_prompt=sys_prompt):
        if tts_module.INTERRUPTED: break
        speak(sentence, print_text=True)


def _try_with_listing(action):
    notebooks = study_engine.list_notebooks()
    if notebooks:
        names = ", ".join([nb["name"] for nb in notebooks])
        speak(f"Which notebook should I {action}? You have: {names}.")
    else:
        speak(f"You don't have any notebooks yet.")
