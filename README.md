# Inner Frontier Podcast Transcripts

Full transcripts for all 79 episodes of [The Inner Frontier](https://theinnerfrontier.com) podcast with Jonny Miller.

Deep dive conversations exploring nervous system regulation, breathwork, psychedelics, inner transformation, embodiment, and what it means to live with more aliveness.

## Repository Structure

```
data/
  transcripts/          # Clean, speaker-labeled Markdown transcripts
    {episode-slug}/
      transcript_clean.md
  site/
    canonical_episode_catalog.json   # Full episode metadata
    canonical_episode_catalog.csv    # Spreadsheet-friendly version
    episode_summary_list.md          # Browseable episode list
    theme_taxonomy.json              # Episodes grouped by theme
    theme_taxonomy.md                # Theme index (Markdown)
scripts/
  inner_frontier_pipeline.py         # Feed parsing, download, transcription
  build_site_catalog.py              # Catalog and taxonomy generation
feed.xml                             # RSS feed snapshot
```

## Quick Start

Browse the transcripts directly on GitHub under [`data/transcripts/`](data/transcripts/).

Each transcript includes:
- YAML frontmatter with episode metadata, guests, and themes
- Speaker-labeled dialogue with periodic timestamps
- Links to the original audio

## Theme Index

Episodes are tagged across 10 themes:

1. **Nervous System & Breathwork** - HRV, vagal tone, polyvagal theory, coherence breathing
2. **Psychedelics & Altered States** - Plant medicine, mystical experience, integration
3. **Inner Transformation & Shadow Work** - Self-inquiry, awareness, meditation, healing
4. **Embodiment & Somatics** - Felt sense, movement, body-based practices
5. **Attention, Distraction & Technology** - Deep work, digital wellness, persuasive design
6. **Meaning, Wonder & Aliveness** - Purpose, awe, beauty, flourishing
7. **Courage, Fear & Resilience** - Vulnerability, burnout, antifragility
8. **Relationships, Ritual & Belonging** - Community, intimacy, rites of passage
9. **Creativity, Curiosity & Self-Authorship** - Identity, calling, narrative, pathless path
10. **Leadership & Conscious Work** - Coaching, entrepreneurship, conscious business

See [`data/site/theme_taxonomy.md`](data/site/theme_taxonomy.md) for the full index.

## Using with AI

These transcripts are designed to work well with LLMs. You can:

- Ask questions about specific episodes or topics across the archive
- Search for what a specific guest said about a topic
- Generate summaries, highlight reels, or thematic compilations
- Cross-reference ideas across different conversations

## Transcription Details

- **Engine:** Deepgram Nova-2
- **Features:** Diarization (speaker identification), smart formatting, punctuation
- **Host:** Jonny Miller (all episodes)
- **Format:** Speaker-labeled Markdown with timestamps every ~5 minutes

## About The Inner Frontier

The Inner Frontier (formerly Curious Humans) is hosted by Jonny Miller, founder of [Nervous System Mastery](https://nsmastery.com). The podcast features deep conversations with researchers, practitioners, and explorers at the intersection of neuroscience, contemplative practice, and human flourishing.

- Website: [theinnerfrontier.com](https://theinnerfrontier.com)
- Newsletter: [The Inner Frontier Newsletter](https://ch.kit.com/f2ecbf5169)
- Twitter/X: [@jonnym1ller](https://twitter.com/jonnym1ller)

## Regenerating Transcripts

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run full pipeline (parse, download, transcribe)
python scripts/inner_frontier_pipeline.py

# Build site catalog and theme taxonomy
python scripts/build_site_catalog.py
```

Requires a [Deepgram](https://deepgram.com) API key in `.env`:
```
DEEPGRAM_API_KEY=your_key_here
```

## License

Transcripts are provided for personal and research use. All podcast content is copyright Jonny Miller / The Inner Frontier.
