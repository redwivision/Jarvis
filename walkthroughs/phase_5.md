# Phase 5 — Web Search & Morning Briefing

## Overview
Phase 5 gave Jarvis access to real-time current events and created a comprehensive "Good Morning" routine.

## Web Search
- **Library:** Migrated to `ddgs` (DuckDuckGo Search) which requires zero API keys.
- **Implementation:** Added `intents/search.py`.
- **Anti-Hallucination:** We prompt the LLM strictly with the extracted DDG web snippets and force it to synthesize an answer natively, ensuring fast and accurate current-events tracking without making things up.

## Morning Briefing
Added logic to respond to conversational greetings with a rich breakdown.
- **Weather API Cascade:** Uses `wttr.in` as the primary fetch, falls back to `Open-Meteo`, and if the internet drops, falls back to a locally cached `weather_cache.json`. (Includes an explicitly created unverified SSL context to bypass macOS strict certificate chains).
- **Personal Touch:** Seamlessly merges the weather, recent reminders from the SQLite notes DB, and any pending `async_jobs` notifications into one fluid spoken paragraph.
