"""
JARVIS Study Engine — The brain behind Phase 3.
Extracts text from PDFs, stores them as searchable notebooks,
and generates study content (summaries, quizzes, flashcards) via the LLM.
"""

import os
import json
import re
import fitz  # pymupdf
from brain.llm_client import get_llm_response

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTEBOOKS_DIR = os.path.join(BASE_DIR, "notebooks")

# Ensure notebooks directory exists
os.makedirs(NOTEBOOKS_DIR, exist_ok=True)


# ─────────────────────────────────────────────
# PDF EXTRACTION
# ─────────────────────────────────────────────

def extract_text_from_pdf(pdf_path):
    """
    Extract full text from a PDF, organized by page.
    Returns a list of dicts: [{"page": 1, "text": "..."}, ...]
    """
    doc = fitz.open(pdf_path)
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text("text").strip()
        if text:  # Skip blank pages
            pages.append({"page": i + 1, "text": text})
    doc.close()
    return pages


def detect_chapters(pages):
    """
    Attempt to detect chapter/unit/section boundaries from the extracted text.
    Uses common patterns like 'Chapter 1', 'Unit 3', 'Section 2.1', etc.
    Returns a list of chapters: [{"title": "Chapter 1: ...", "content": "...", "pages": "1-5"}, ...]
    """
    chapter_pattern = re.compile(
        r'^(?:chapter|unit|section|module|lesson|part)\s+(\d+[\.\d]*)\s*[:\-–—]?\s*(.*)',
        re.IGNORECASE | re.MULTILINE
    )
    
    chapters = []
    current_chapter = None
    current_text = []
    current_start_page = 1
    
    for page_data in pages:
        text = page_data["text"]
        page_num = page_data["page"]
        
        # Search for chapter headings in this page
        matches = list(chapter_pattern.finditer(text))
        
        if matches:
            for match in matches:
                # Save previous chapter
                if current_chapter or current_text:
                    chapters.append({
                        "title": current_chapter or "Introduction",
                        "content": "\n".join(current_text),
                        "pages": f"{current_start_page}-{page_num - 1}" if page_num > current_start_page else str(current_start_page)
                    })
                    current_text = []
                
                chapter_num = match.group(1)
                chapter_title = match.group(2).strip() or ""
                # Try to detect if it's unit, chapter, etc.
                heading_type = match.group(0).split()[0].capitalize()
                current_chapter = f"{heading_type} {chapter_num}" + (f": {chapter_title}" if chapter_title else "")
                current_start_page = page_num
                
                # Add text after the match
                remaining = text[match.end():].strip()
                if remaining:
                    current_text.append(remaining)
        else:
            current_text.append(text)
    
    # Don't forget the last chapter
    if current_text:
        last_page = pages[-1]["page"] if pages else current_start_page
        chapters.append({
            "title": current_chapter or "Full Content",
            "content": "\n".join(current_text),
            "pages": f"{current_start_page}-{last_page}" if last_page > current_start_page else str(current_start_page)
        })
    
    # If no chapters detected, treat the whole thing as one
    if not chapters:
        full_text = "\n".join([p["text"] for p in pages])
        chapters = [{
            "title": "Full Content",
            "content": full_text,
            "pages": f"1-{pages[-1]['page']}" if pages else "1"
        }]
    
    return chapters


# ─────────────────────────────────────────────
# NOTEBOOK STORAGE
# ─────────────────────────────────────────────

def save_notebook(name, chapters, source_pdf):
    """Save extracted content as a notebook JSON file."""
    notebook = {
        "name": name,
        "source": os.path.basename(source_pdf),
        "chapter_count": len(chapters),
        "chapters": chapters
    }
    filepath = os.path.join(NOTEBOOKS_DIR, f"{name.lower().replace(' ', '_')}.json")
    with open(filepath, "w") as f:
        json.dump(notebook, f, indent=2)
    return filepath


def load_notebook(name):
    """Load a notebook by name (fuzzy match)."""
    name_clean = name.lower().strip()
    
    # Try exact match first
    exact_path = os.path.join(NOTEBOOKS_DIR, f"{name_clean.replace(' ', '_')}.json")
    if os.path.exists(exact_path):
        with open(exact_path) as f:
            return json.load(f)
    
    # Fuzzy match: find notebooks containing the search term
    for filename in os.listdir(NOTEBOOKS_DIR):
        if filename.endswith(".json") and name_clean in filename.lower():
            with open(os.path.join(NOTEBOOKS_DIR, filename)) as f:
                return json.load(f)
    
    return None


def list_notebooks():
    """List all available notebooks."""
    notebooks = []
    for filename in os.listdir(NOTEBOOKS_DIR):
        if filename.endswith(".json"):
            with open(os.path.join(NOTEBOOKS_DIR, filename)) as f:
                data = json.load(f)
                notebooks.append({
                    "name": data["name"],
                    "chapters": data["chapter_count"],
                    "source": data.get("source", "unknown")
                })
    return notebooks


def get_chapter_content(notebook, chapter_query):
    """
    Get content for specific chapter(s) from a notebook.
    Supports: 'chapter 3', 'unit 4 and 5', 'all', etc.
    """
    if not notebook or "chapters" not in notebook:
        return None
    
    chapters = notebook["chapters"]
    
    # If 'all' or no specific chapter, return everything
    if not chapter_query or "all" in chapter_query.lower():
        return "\n\n".join([f"## {ch['title']}\n{ch['content']}" for ch in chapters])
    
    # Extract chapter numbers from query
    numbers = re.findall(r'\d+', chapter_query)
    if not numbers:
        # Try matching by title keyword
        matched = []
        for ch in chapters:
            if chapter_query.lower() in ch["title"].lower():
                matched.append(ch)
        if matched:
            return "\n\n".join([f"## {ch['title']}\n{ch['content']}" for ch in matched])
        # Return everything if no specific match
        return "\n\n".join([f"## {ch['title']}\n{ch['content']}" for ch in chapters])
    
    # Match by chapter number
    matched = []
    for num in numbers:
        for ch in chapters:
            ch_nums = re.findall(r'\d+', ch["title"])
            if num in ch_nums and ch not in matched:
                matched.append(ch)
    
    if matched:
        return "\n\n".join([f"## {ch['title']}\n{ch['content']}" for ch in matched])
    
    # Fallback: return all
    return "\n\n".join([f"## {ch['title']}\n{ch['content']}" for ch in chapters])


# ─────────────────────────────────────────────
# CONTENT GENERATION (THE MAGIC)
# ─────────────────────────────────────────────

# Max chars to send to LLM (Groq has context limits)
MAX_CONTEXT_CHARS = 12000

def _truncate(text, max_chars=MAX_CONTEXT_CHARS):
    """Truncate text to fit within LLM context window."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n[...content truncated for length...]"


def generate_summary(content, topic=""):
    """Generate a clear, structured summary of the content."""
    prompt = f"""You are an expert tutor. Summarize the following study material clearly and thoroughly.

RULES:
- Use clear headings and bullet points
- Highlight key formulas, definitions, and theorems
- Keep it concise but don't skip important concepts
- Write it so a student can review it quickly before an exam
- Make connections between related concepts

MATERIAL:
{_truncate(content)}

Generate the summary now:"""

    return get_llm_response(prompt, system_prompt="You are a world-class tutor creating study summaries.", temperature=0.3)


def generate_quiz(content, topic="", num_questions=5):
    """Generate a quiz with questions and answers."""
    prompt = f"""You are an expert exam writer. Create a {num_questions}-question quiz from the following material.

RULES:
- Mix question types: multiple choice (4 options), short answer, and true/false
- Questions should test UNDERSTANDING, not just memorization
- Include tricky but fair questions that test common misconceptions
- After ALL questions, provide an ANSWER KEY with brief explanations

FORMAT:
Q1. [question]
a) ...
b) ...
c) ...
d) ...

Q2. True or False: [statement]

(etc.)

--- ANSWER KEY ---
Q1. [correct answer] — [brief explanation]
(etc.)

MATERIAL:
{_truncate(content)}

Generate the quiz now:"""

    return get_llm_response(prompt, system_prompt="You are a challenging but fair exam writer.", temperature=0.4)


def generate_flashcards(content, topic="", num_cards=10):
    """Generate flashcard pairs (front/back)."""
    prompt = f"""Create {num_cards} high-quality flashcards from this study material.

RULES:
- Front: A clear, specific question or prompt
- Back: A concise, accurate answer
- Cover the most important concepts, formulas, and definitions
- Make them useful for quick revision
- Include mnemonics or memory tricks where helpful

FORMAT (use this EXACT format):
CARD 1
Front: [question]
Back: [answer]

CARD 2
Front: [question]
Back: [answer]

(etc.)

MATERIAL:
{_truncate(content)}

Generate the flashcards now:"""

    return get_llm_response(prompt, system_prompt="You are a study coach creating flashcards for rapid revision.", temperature=0.3)


def generate_mindmap(content, topic=""):
    """Generate a text-based mind map / concept map."""
    prompt = f"""Create a detailed mind map / concept map from this study material.

RULES:
- Use indented text to show hierarchy and relationships
- Start with the main topic at the center
- Branch out into subtopics, then details
- Show connections between related concepts with arrows (→)
- Keep each node concise (3-5 words max)

FORMAT (use indentation and symbols):
📌 MAIN TOPIC
  ├── Subtopic 1
  │   ├── Key detail
  │   ├── Key detail → Related concept
  │   └── Formula: [formula]
  ├── Subtopic 2
  │   ├── Key detail
  │   └── Key detail
  └── Subtopic 3
      ├── Key detail
      └── Key detail

MATERIAL:
{_truncate(content)}

Generate the mind map now:"""

    return get_llm_response(prompt, system_prompt="You are a visual learning expert creating concept maps.", temperature=0.3)


# ─────────────────────────────────────────────
# PDF FILE FINDER
# ─────────────────────────────────────────────

COMMON_PDF_DIRS = [
    os.path.expanduser("~/Downloads"),
    os.path.expanduser("~/Desktop"),
    os.path.expanduser("~/Documents"),
]

def find_pdf(filename_hint):
    """
    Search common directories for a PDF matching the hint.
    Returns the full path if found, None otherwise.
    """
    hint_lower = filename_hint.lower().replace(".pdf", "").strip()
    
    for directory in COMMON_PDF_DIRS:
        if not os.path.exists(directory):
            continue
        for f in os.listdir(directory):
            if f.lower().endswith(".pdf") and hint_lower in f.lower():
                return os.path.join(directory, f)
    
    # Also check if the hint is already a full path
    if os.path.exists(filename_hint):
        return filename_hint
    
    return None
