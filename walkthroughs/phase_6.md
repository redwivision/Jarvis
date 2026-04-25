# Phase 6 — The Movie Concierge & Context-Aware Router

## Overview
We transformed Jarvis into a brilliant movie and television concierge natively powered by TMDB, an interactive Watchlist, and introduced Context-Aware "Short Term Memory" into the Intent Router.

## TMDB Engine
- **Conversational Intelligence:** Rather than just hitting a search endpoint, we built a 4-mode intent parser (`intents/movie.py`).
- **Modes:** 
   1. `SEARCH` (direct exact queries)
   2. `DISCOVER` (handles fuzzy requests like "funny thriller NOT anime")
   3. `TRENDING` (extracts weekly hits)
   4. `RECOMMEND` (takes a show you finished and finds similar ones).
- **Free Streaming Filter:** Jarvis intercepts the `watch/providers` API. We hardcoded filters for ad-supported free tiers (`Tubi`, `Pluto`, `Freevee`). Jarvis will seamlessly announce "It is currently streaming for free on Tubi" rather than telling you to buy it.

## Interactive Watchlist (CRUD)
We built a dedicated SQLite table (`intents/watchlist.py`). 
- Features standard Add/Read/Remove functionality.
- **The "Remove and Replace" trigger:** If you say, "I hated this show, remove it and find me another," Jarvis deletes it from memory and dynamically delegates back to `movie.py`'s `RECOMMEND` logic in a single breath.

## Context-Aware Routing (Short Term Memory)
**The Problem:** The intent classifier operated statelessly. If the user said "Who directed it?", the router would blindly send "it" to DuckDuckGo.
**The Solution:** In `brain/intent_router.py`, we injected `conversation.get_history()`. The LLM classifying your voice now resolves ambiguous pronouns (*what is that?*) against the last 5 turns of conversation, rewriting the payload absolute (e.g. *What is The CW*). Jarvis can now expertly handle multi-turn conversational follow-ups across all phases.
