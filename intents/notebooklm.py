"""
NotebookLM-style voice command handlers for Jarvis.
Handles creating notebooks from PDFs and generating study content.
Uses LLM for robust parameter extraction to bypass STT hallucinations.
"""

import os
import re
import json
from audio.tts import speak
from audio import tts as tts_module
from brain.llm_client import stream_llm_response_sentences, groq_client, get_llm_response
from brain import study_engine


def handle_notebook(payload, full_text=""):
    """
    Master handler for all notebook/study commands.
    Analyzes the command using a fast LLM to handle STT errors perfectly.
    """
    text = full_text or payload
    notebooks = study_engine.list_notebooks()
    notebook_names = [nb["name"] for nb in notebooks] if notebooks else []
    
    sys_prompt = f"""
    You are a fast study assistant command parser. 
    Known user notebooks: {notebook_names}
    
    The user is asking to do something with their study notebooks.
    Watch out for STT hallucinations (e.g., "Samurai's" = "Summarize", "not books" = "notebooks", "economic stop pdf" = "Economics.pdf").
    
    Classify the ACTION as exactly one of: CREATE, SUMMARIZE, QUIZ, FLASHCARD, MINDMAP, LIST.
    Extract the NOTEBOOK name (auto-correct spelling to match Known notebooks if close). If creating, extract the PDF name.
    Extract the CHAPTER if specified (e.g. "unit 4").
    
    Reply ONLY with raw JSON:
    {{"action": "ACTION", "notebook": "name or inferred subject", "chapter": "chapter limit or null"}}
    """
    
    try:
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
    except Exception as e:
        print(f"[Study LLM Parse Error] {e}")
        action = "SUMMARIZE"
        notebook = payload
        chapter = None
        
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
    else:
        _handle_summary(notebook, chapter)


def _handle_create_notebook(pdf_hint):
    """Create a notebook from a PDF file."""
    if not pdf_hint:
        speak("What's the name of the PDF? Just tell me the filename and I'll find it in your Downloads or Desktop.")
        return
    
    # Strip extension/bad characters to find the root name
    clean_hint = re.sub(r'(?i)\.pdf$', '', pdf_hint).strip()
    
    # Search for the PDF
    pdf_path = study_engine.find_pdf(clean_hint)
    
    if not pdf_path:
        speak(f"I couldn't find a PDF matching {clean_hint} in your Downloads, Desktop, or Documents folders.")
        return
    
    filename = os.path.basename(pdf_path)
    speak(f"Found {filename}. Extracting content now.")
    
    # Extract text
    pages = study_engine.extract_text_from_pdf(pdf_path)
    
    if not pages:
        speak("The PDF appears to be empty or scanned. I can only process text-based PDFs right now.")
        return
    
    # Detect chapters
    chapters = study_engine.detect_chapters(pages)
    
    # Create notebook name from PDF filename
    notebook_name = os.path.splitext(filename)[0]
    notebook_name = re.sub(r'[^\w\s-]', '', notebook_name).strip()
    
    # Save
    filepath = study_engine.save_notebook(notebook_name, chapters, pdf_path)
    
    chapter_count = len(chapters)
    chapter_titles = [ch["title"] for ch in chapters[:5]]
    
    summary = f"Notebook '{notebook_name}' created with {chapter_count} sections"
    if chapter_titles and chapters[0]["title"] != "Full Content":
        summary += ". I detected: " + ", ".join(chapter_titles)
    
    sys_prompt = "You are Jarvis. You just created a study notebook. Confirm it enthusiastically in 1-2 natural sentences. Mention the notebook name and number of chapters/sections."
    print("Jarvis: ", end="", flush=True)
    for sentence in stream_llm_response_sentences(summary, system_prompt=sys_prompt):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
    print()


def _handle_summary(notebook_name, chapter_query):
    """Generate a summary from a notebook."""
    if not notebook_name:
        _try_with_listing("summarize")
        return
    
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"I don't have a notebook called {notebook_name}. Say 'list notebooks' to see what's available.")
        return
    
    content = study_engine.get_chapter_content(notebook, chapter_query)
    if not content:
        speak("I couldn't find that section in the notebook.")
        return
    
    speak("Generating summary. One moment.")
    summary = study_engine.generate_summary(content, topic=notebook_name)
    
    print("Jarvis: ", end="", flush=True)
    sentences = re.split(r'(?<=[.!?])\s+', summary)
    for sentence in sentences:
        if tts_module.INTERRUPTED:
            break
        clean = sentence.strip()
        if clean and len(clean) > 3:
            print(clean + " ", end="", flush=True)
            speak(clean, print_text=False)
    print()


def _handle_quiz(notebook_name, chapter_query):
    """Generate a quiz from a notebook."""
    if not notebook_name:
        _try_with_listing("quiz")
        return
    
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"I don't have a notebook called {notebook_name}.")
        return
    
    content = study_engine.get_chapter_content(notebook, chapter_query)
    if not content:
        speak("I couldn't find that section.")
        return
    
    speak("Creating a quiz for you. Give me a moment.")
    quiz = study_engine.generate_quiz(content, topic=notebook_name)
    
    print("\n" + "="*50)
    print(" QUIZ")
    print("="*50)
    print(quiz)
    print("="*50 + "\n")
    
    quiz_part = quiz.split("ANSWER KEY")[0] if "ANSWER KEY" in quiz else quiz
    sentences = re.split(r'(?<=[.!?])\s+', quiz_part)
    
    speak("Here's your quiz. I'll read the questions, and the full quiz with answers is printed in your terminal.")
    for sentence in sentences[:15]:
        if tts_module.INTERRUPTED:
            break
        clean = sentence.strip()
        if clean and len(clean) > 3:
            speak(clean, print_text=False)


def _handle_flashcards(notebook_name, chapter_query):
    """Generate flashcards from a notebook."""
    if not notebook_name:
        _try_with_listing("create flashcards for")
        return
    
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"I don't have a notebook called {notebook_name}.")
        return
    
    content = study_engine.get_chapter_content(notebook, chapter_query)
    if not content:
        speak("I couldn't find that section.")
        return
    
    speak("Generating flashcards. Hold on.")
    cards = study_engine.generate_flashcards(content, topic=notebook_name)
    
    print("\n" + "="*50)
    print(" FLASHCARDS")
    print("="*50)
    print(cards)
    print("="*50 + "\n")
    
    card_count = len(re.findall(r'CARD \d+|Front:', cards, re.IGNORECASE))
    speak(f"Done! I've created {card_count} flashcards. They're printed in your terminal. Want me to read them out?")


def _handle_mindmap(notebook_name, chapter_query):
    """Generate a mind map from a notebook."""
    if not notebook_name:
        _try_with_listing("create a mind map for")
        return
    
    notebook = study_engine.load_notebook(notebook_name)
    if not notebook:
        speak(f"I don't have a notebook called {notebook_name}.")
        return
    
    content = study_engine.get_chapter_content(notebook, chapter_query)
    if not content:
        speak("I couldn't find that section.")
        return
    
    speak("Building your mind map.")
    mindmap = study_engine.generate_mindmap(content, topic=notebook_name)
    
    print("\n" + "="*50)
    print(" MIND MAP")
    print("="*50)
    print(mindmap)
    print("="*50 + "\n")
    
    speak("Mind map is ready and printed in your terminal. It shows the key concepts and how they connect.")


def _handle_list_notebooks():
    """List all available notebooks."""
    notebooks = study_engine.list_notebooks()
    
    if not notebooks:
        speak("You don't have any notebooks yet. Say 'create a notebook from' followed by a PDF name to get started.")
        return
    
    names = [nb["name"] for nb in notebooks]
    listing = ", ".join(names)
    
    sys_prompt = "You are Jarvis. List the user's available study notebooks naturally. Keep it brief."
    print("Jarvis: ", end="", flush=True)
    for sentence in stream_llm_response_sentences(f"Available notebooks: {listing}", system_prompt=sys_prompt):
        if tts_module.INTERRUPTED:
            break
        print(sentence + " ", end="", flush=True)
        speak(sentence, print_text=False)
    print()


def _try_with_listing(action):
    """When no notebook specified, list available ones."""
    notebooks = study_engine.list_notebooks()
    if notebooks:
        names = ", ".join([nb["name"] for nb in notebooks])
        speak(f"Which notebook should I {action}? You have: {names}.")
    else:
        speak(f"You don't have any notebooks yet. Create one first by saying 'create a notebook from' and the PDF name.")
