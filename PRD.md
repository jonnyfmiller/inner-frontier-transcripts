# Inner Frontier Transcript Archive — PRD

## Overview
Build a public transcript archive for The Inner Frontier podcast (79 episodes, ~106 hours).
Model: https://github.com/paulmil11/pathless-path-transcripts

## Data Source
- RSS feed: `https://feeds.transistor.fm/the-inner-frontier`
- Feed already downloaded to `feed.xml` in this repo root
- All episodes hosted on Transistor

## Pipeline Steps

### 1. Parse RSS Feed → Episode Metadata
- Parse `feed.xml` and extract: title, publish date, audio URL, description, duration, episode number, guests
- Extract guest names from episode titles (pattern: "Topic with Guest Name")
- Output: `data/site/canonical_episode_catalog.json` and `.csv`
- Host is always "Jonny Miller" unless title indicates otherwise

### 2. Download Audio
- Download all 79 episode MP3s to `data/audio/`
- Name files by slug (e.g., `2025-09-30-defence-against-dark-arts-distraction-jay-vidyarthi.mp3`)
- Skip already-downloaded files (idempotent)
- Show progress

### 3. Transcribe with Deepgram
- Use Deepgram Nova-2 with diarization enabled
- API key: read from `.env` file (`DEEPGRAM_API_KEY`)
- For each episode:
  - Send audio to Deepgram API
  - Save raw JSON response to `data/raw/{slug}/deepgram_response.json`
  - Parse into clean speaker-labeled Markdown with timestamps
  - Map speakers: use guest name from metadata + "Jonny" as host
- Rate limit: process sequentially, no parallel transcription needed
- Skip episodes that already have a `transcript_clean.md`

### 4. Clean Transcripts → Markdown
- Output: `data/transcripts/{slug}/transcript_clean.md`
- Each transcript includes YAML frontmatter:
  ```yaml
  slug: episode-slug
  title: Episode Title
  episode_number: 42
  publish_date: "2024-01-15"
  audio_url: https://...
  episode_url: https://theinnerfrontier.com/episodes/...
  summary: First paragraph of description
  primary_theme: Nervous System & Breathwork
  themes:
    - Nervous System & Breathwork
    - Embodiment & Somatics
  host: Jonny Miller
  guests:
    - Guest Name
  speakers:
    - Jonny Miller
    - Guest Name
  transcription_backend: deepgram
  transcription_model: nova-2
  ```
- Speaker-labeled transcript with timestamps every few minutes

### 5. Theme Taxonomy
- Apply these 10 themes to each episode (primary + secondary):
  1. Nervous System & Breathwork
  2. Psychedelics & Altered States
  3. Inner Transformation & Shadow Work
  4. Embodiment & Somatics
  5. Attention, Distraction & Technology
  6. Meaning, Wonder & Aliveness
  7. Courage, Fear & Resilience
  8. Relationships, Ritual & Belonging
  9. Creativity, Curiosity & Self-Authorship
  10. Leadership & Conscious Work
- Theme assignment: based on title + description (heuristic matching with keyword lists)
- Output: `data/site/theme_taxonomy.json` and `data/site/theme_taxonomy.md`

### 6. Build Site Catalog
- `data/site/canonical_episode_catalog.json` — full metadata for all episodes
- `data/site/canonical_episode_catalog.csv` — spreadsheet-friendly
- `data/site/episode_summary_list.md` — browseable list with summaries
- `data/site/theme_taxonomy.md` — episodes grouped by theme

### 7. README
- Match the quality/structure of the pathless-path-transcripts README
- Include: about the podcast, repo structure, quick start, usage with AI, theme index
- Link to theinnerfrontier.com

## Technical Details
- Language: Python 3
- Dependencies: httpx, pyyaml, rich (for progress), typer (for CLI)
- Deepgram SDK: use `deepgram-sdk` Python package OR raw HTTP API
- All scripts in `scripts/` directory
- `.env` file for API key (not committed)
- `.gitignore` for audio files, raw JSON, .env, __pycache__

## File Structure
```
inner-frontier-transcripts/
├── .env                          # (not committed) DEEPGRAM_API_KEY=xxx
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
├── feed.xml                      # RSS feed snapshot
├── data/
│   ├── audio/                    # (not committed) downloaded MP3s
│   ├── raw/                      # (not committed) Deepgram JSON responses
│   ├── site/
│   │   ├── canonical_episode_catalog.csv
│   │   ├── canonical_episode_catalog.json
│   │   ├── episode_summary_list.md
│   │   ├── theme_taxonomy.json
│   │   └── theme_taxonomy.md
│   └── transcripts/
│       └── {episode-slug}/
│           └── transcript_clean.md
└── scripts/
    ├── inner_frontier_pipeline.py    # Main pipeline (parse, download, transcribe, clean)
    └── build_site_catalog.py         # Generate site catalog + theme taxonomy
```

## Important Notes
- The Deepgram API key from the main OpenClaw .env is: check `~/openclaw/.env` for DEEPGRAM_API_KEY
- Audio files should NOT be committed (add to .gitignore)
- Raw Deepgram JSON should NOT be committed
- Transcripts (the clean markdown) SHOULD be committed
- This will cost approximately $59 for Deepgram transcription
- Make the pipeline idempotent — can resume if interrupted
- Process episodes oldest-first (chronological order)
