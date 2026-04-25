# Phase 3 — Custom Study Engine (NotebookLM Clone)

## Overview
Instead of trying to remote-control Google's NotebookLM browser UI (which is slow, fragile, and API-less), we built our own native Study Engine inside Jarvis.

## Key Changes
- **PyMuPDF Extraction:** We implemented `intents/notebooklm.py` to extract text from heavy educational PDFs.
- **TOC-Aware Parsing:** The engine detects Table of Contents bounds so it doesn't accidentally read glossaries or appendicies when the user just asks for chapter 3.
- **LLM Generators:** We created specialized zero-shot prompting structures for generating:
  1. Summaries
  2. Multi-choice Quizzes
  3. Flashcards
  4. Mindmaps
- **Notebook Saving:** Output is saved persistently as JSON files in the `notebooks/` directory.

## Decisions Made
We realized that trying to pipe massive amounts of text through a local LLM would melt the M1 Mac's 8GB RAM, and remote LLMs run into heavy token limits. This necessitated the architecture pivot in Phase 4.
