#!/usr/bin/env python3
"""Inner Frontier Podcast transcript pipeline.

Parses RSS feed, downloads MP3s, transcribes with Deepgram Nova-2,
and produces clean speaker-labeled Markdown transcripts.
"""

import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from html import unescape
from pathlib import Path
from typing import Optional

import httpx
import yaml
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)

console = Console()

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
FEED_PATH = PROJECT_ROOT / "feed.xml"
AUDIO_DIR = PROJECT_ROOT / "data" / "audio"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
TRANSCRIPTS_DIR = PROJECT_ROOT / "data" / "transcripts"
SITE_DIR = PROJECT_ROOT / "data" / "site"

load_dotenv(PROJECT_ROOT / ".env")
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")

# RSS namespaces
NS = {
    "itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
    "podcast": "https://podcastindex.org/namespace/1.0",
    "content": "http://purl.org/rss/1.0/modules/content/",
}

# Theme taxonomy with keyword matching
THEMES = {
    "Nervous System & Breathwork": [
        "nervous system", "breathwork", "breath", "vagus", "polyvagal",
        "regulation", "dysregulation", "nsm", "nervous system mastery",
        "HRV", "heart rate variability", "coherence", "somatic",
        "calm", "stress response", "fight or flight", "parasympathetic",
        "sympathetic", "arousal", "stateshift", "interoception",
    ],
    "Psychedelics & Altered States": [
        "psychedelic", "psilocybin", "mdma", "ayahuasca", "ketamine",
        "altered state", "mystical", "entheogen", "trip", "ceremony",
        "dmt", "lsd", "mushroom", "plant medicine", "non-ordinary",
        "jhana", "absorption", "peak experience",
    ],
    "Inner Transformation & Shadow Work": [
        "shadow", "inner work", "transformation", "healing", "therapy",
        "trauma", "integration", "inner child", "parts work", "IFS",
        "self-inquiry", "awakening", "consciousness", "ego",
        "awareness", "mindfulness", "meditation", "contemplat",
        "inner frontier", "growth", "personal development",
    ],
    "Embodiment & Somatics": [
        "embodiment", "somatic", "body", "felt sense", "movement",
        "yoga", "dance", "martial art", "tai chi", "qigong",
        "feldenkrais", "alexander technique", "posture", "fascia",
        "tension", "release", "physical", "sensation",
    ],
    "Attention, Distraction & Technology": [
        "attention", "distraction", "technology", "digital", "phone",
        "social media", "screen", "focus", "deep work", "flow state",
        "AI", "artificial intelligence", "internet", "addiction",
        "persuasive design", "dark arts", "reclaim",
    ],
    "Meaning, Wonder & Aliveness": [
        "meaning", "wonder", "awe", "aliveness", "purpose", "joy",
        "beauty", "gratitude", "flourishing", "wellbeing", "vitality",
        "play", "adventure", "curiosity", "exploration", "delight",
        "sacred", "mystery", "enchantment",
    ],
    "Courage, Fear & Resilience": [
        "courage", "fear", "resilience", "vulnerability", "risk",
        "bravery", "grit", "perseverance", "adversity", "challenge",
        "struggle", "overcome", "strength", "endurance", "burnout",
        "recovery", "antifragile", "stress",
    ],
    "Relationships, Ritual & Belonging": [
        "relationship", "community", "belonging", "ritual", "ceremony",
        "connection", "love", "marriage", "friendship", "tribe",
        "intimacy", "attachment", "family", "parenting", "partnership",
        "gathering", "rites of passage", "initiation",
    ],
    "Creativity, Curiosity & Self-Authorship": [
        "creativity", "creative", "curiosity", "curious", "writing",
        "art", "music", "self-authorship", "pathless path", "identity",
        "calling", "vocation", "expression", "craft", "maker",
        "storytelling", "narrative", "belief",
    ],
    "Leadership & Conscious Work": [
        "leadership", "work", "business", "entrepreneur", "career",
        "productivity", "performance", "coaching", "mentor", "decision",
        "strategy", "management", "team", "organization", "mission",
        "impact", "service", "conscious business",
    ],
}


def slugify(text: str) -> str:
    """Convert text to URL-friendly slug."""
    text = text.lower()
    text = re.sub(r"[''']", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = text.strip("-")
    return text


def strip_html(html: str) -> str:
    """Remove HTML tags and decode entities."""
    text = re.sub(r"<[^>]+>", " ", html)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_guest(title: str) -> Optional[str]:
    """Extract guest name from episode title."""
    # Pattern: "Topic with Guest Name"
    match = re.search(r"\bwith\s+(.+)$", title, re.IGNORECASE)
    if match:
        guest = match.group(1).strip()
        # Clean up trailing punctuation
        guest = re.sub(r"[.!?]+$", "", guest).strip()
        # Skip if it looks like a phrase, not a name
        if len(guest.split()) <= 5 and guest[0].isupper():
            return guest
    return None


def parse_feed() -> list[dict]:
    """Parse feed.xml and return episode metadata, oldest-first."""
    console.print("[bold blue]Parsing RSS feed...[/]")
    tree = ET.parse(FEED_PATH)
    root = tree.getroot()
    channel = root.find("channel")

    episodes = []
    for item in channel.findall("item"):
        title = item.findtext("title", "")
        ep_num_str = item.findtext("itunes:episode", None, NS)
        ep_num = int(ep_num_str) if ep_num_str else None

        pub_date_str = item.findtext("pubDate", "")
        pub_date = None
        if pub_date_str:
            try:
                pub_date = datetime.strptime(
                    pub_date_str.strip(), "%a, %d %b %Y %H:%M:%S %z"
                )
            except ValueError:
                pass

        enclosure = item.find("enclosure")
        audio_url = enclosure.get("url", "") if enclosure is not None else ""

        description = item.findtext("description", "")
        description_text = strip_html(description)

        duration_str = item.findtext("itunes:duration", "0", NS)
        try:
            duration = int(duration_str)
        except ValueError:
            duration = 0

        link = item.findtext("link", "")

        guest = extract_guest(title)

        # Build slug: date-title
        date_prefix = pub_date.strftime("%Y-%m-%d") if pub_date else "unknown"
        title_slug = slugify(title)
        slug = f"{date_prefix}-{title_slug}"

        # Assign themes
        search_text = f"{title} {description_text}".lower()
        theme_scores = {}
        for theme, keywords in THEMES.items():
            score = sum(1 for kw in keywords if kw.lower() in search_text)
            if score > 0:
                theme_scores[theme] = score

        sorted_themes = sorted(theme_scores, key=theme_scores.get, reverse=True)
        primary_theme = sorted_themes[0] if sorted_themes else "Inner Transformation & Shadow Work"
        secondary_themes = sorted_themes[:3] if len(sorted_themes) >= 3 else sorted_themes

        episodes.append({
            "title": title,
            "episode_number": ep_num,
            "publish_date": pub_date.strftime("%Y-%m-%d") if pub_date else None,
            "publish_datetime": pub_date,
            "audio_url": audio_url,
            "episode_url": link,
            "description": description_text,
            "summary": description_text[:500] if description_text else "",
            "duration_seconds": duration,
            "slug": slug,
            "host": "Jonny Miller",
            "guest": guest,
            "guests": [guest] if guest else [],
            "speakers": ["Jonny Miller"] + ([guest] if guest else []),
            "primary_theme": primary_theme,
            "themes": secondary_themes if secondary_themes else [primary_theme],
        })

    # Sort oldest-first (chronological)
    episodes.sort(key=lambda e: e.get("publish_datetime") or datetime.min.replace(tzinfo=None))

    # Fix: remove datetime objects (not JSON-serializable)
    for ep in episodes:
        ep.pop("publish_datetime", None)

    console.print(f"[green]Found {len(episodes)} episodes[/]")
    return episodes


def download_episode(episode: dict) -> Path:
    """Download an episode MP3, skipping if already exists."""
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{episode['slug']}.mp3"
    filepath = AUDIO_DIR / filename

    if filepath.exists() and filepath.stat().st_size > 1_000_000:
        return filepath

    url = episode["audio_url"]
    console.print(f"  Downloading: {episode['title'][:60]}...")

    with httpx.Client(timeout=300, follow_redirects=True) as client:
        with client.stream("GET", url) as response:
            response.raise_for_status()
            total = int(response.headers.get("content-length", 0))
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
            ) as progress:
                task = progress.add_task("Downloading", total=total)
                with open(filepath, "wb") as f:
                    for chunk in response.iter_bytes(chunk_size=65536):
                        f.write(chunk)
                        progress.update(task, advance=len(chunk))

    return filepath


def transcribe_episode(episode: dict, audio_path: Path) -> dict:
    """Transcribe audio with Deepgram Nova-2 + diarization."""
    slug = episode["slug"]
    raw_dir = RAW_DIR / slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_path = raw_dir / "deepgram_response.json"

    # Check if raw response already exists
    if raw_path.exists() and raw_path.stat().st_size > 100:
        console.print(f"  Using cached Deepgram response for: {slug}")
        with open(raw_path) as f:
            return json.load(f)

    console.print(f"  Transcribing: {episode['title'][:60]}...")

    file_size = audio_path.stat().st_size
    console.print(f"  Audio file size: {file_size / 1_000_000:.1f} MB")

    url = "https://api.deepgram.com/v1/listen"
    params = {
        "model": "nova-2",
        "diarize": "true",
        "smart_format": "true",
        "paragraphs": "true",
        "utterances": "true",
        "punctuate": "true",
    }

    headers = {
        "Authorization": f"Token {DEEPGRAM_API_KEY}",
        "Content-Type": "audio/mpeg",
    }

    # Stream the file to Deepgram
    with open(audio_path, "rb") as audio_file:
        with httpx.Client(timeout=httpx.Timeout(600.0, connect=30.0)) as client:
            start_time = time.time()
            response = client.post(
                url, params=params, headers=headers, content=audio_file.read()
            )
            elapsed = time.time() - start_time
            console.print(f"  Deepgram response in {elapsed:.1f}s")

    if response.status_code != 200:
        console.print(f"  [red]Deepgram error {response.status_code}: {response.text[:200]}[/]")
        raise Exception(f"Deepgram API error: {response.status_code}")

    result = response.json()

    # Save raw response
    with open(raw_path, "w") as f:
        json.dump(result, f, indent=2)

    return result


def build_transcript_markdown(episode: dict, deepgram_response: dict) -> str:
    """Convert Deepgram response to clean speaker-labeled Markdown."""
    guest = episode.get("guest")
    host = "Jonny Miller"

    # Build speaker map from diarization
    # Deepgram uses speaker indices (0, 1, etc.)
    # We need to map them to real names
    speaker_map = {}

    # Extract utterances for speaker-labeled output
    utterances = deepgram_response.get("results", {}).get("utterances", [])

    if utterances:
        # Count words per speaker to determine who is host (usually speaks more)
        speaker_word_counts = {}
        for utt in utterances:
            spk = utt.get("speaker", 0)
            words = len(utt.get("transcript", "").split())
            speaker_word_counts[spk] = speaker_word_counts.get(spk, 0) + words

        # Sort speakers by word count, most talkative first
        sorted_speakers = sorted(
            speaker_word_counts.keys(),
            key=lambda s: speaker_word_counts[s],
            reverse=True,
        )

        if guest:
            # For guest episodes: host is usually the one who talks most,
            # but not always. Use first speaker of the episode as a hint.
            first_speaker = utterances[0].get("speaker", 0) if utterances else 0
            # Typically the host opens the show
            speaker_map[first_speaker] = host
            for spk in sorted_speakers:
                if spk not in speaker_map:
                    if guest and guest not in speaker_map.values():
                        speaker_map[spk] = guest
                    else:
                        speaker_map[spk] = f"Speaker {spk}"
        else:
            # Solo episode
            for spk in sorted_speakers:
                speaker_map[spk] = host

    # Build YAML frontmatter
    frontmatter = {
        "slug": episode["slug"],
        "title": episode["title"],
        "episode_number": episode["episode_number"],
        "publish_date": episode["publish_date"],
        "audio_url": episode["audio_url"],
        "episode_url": episode["episode_url"],
        "summary": episode["summary"][:500],
        "primary_theme": episode["primary_theme"],
        "themes": episode["themes"],
        "host": host,
        "guests": episode["guests"],
        "speakers": list(set(speaker_map.values())),
        "transcription_backend": "deepgram",
        "transcription_model": "nova-2",
    }

    lines = ["---"]
    lines.append(yaml.dump(frontmatter, default_flow_style=False, allow_unicode=True, sort_keys=False).strip())
    lines.append("---")
    lines.append("")
    lines.append(f"# {episode['title']}")
    lines.append("")

    if guest:
        lines.append(f"**Host:** {host}  ")
        lines.append(f"**Guest:** {guest}  ")
    else:
        lines.append(f"**Host:** {host}  ")
    lines.append(f"**Published:** {episode['publish_date']}  ")
    if episode["duration_seconds"]:
        mins = episode["duration_seconds"] // 60
        lines.append(f"**Duration:** {mins} minutes  ")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Write transcript from utterances
    if utterances:
        current_speaker = None
        timestamp_interval = 300  # Insert timestamp every 5 minutes
        last_timestamp = -timestamp_interval

        for utt in utterances:
            spk = utt.get("speaker", 0)
            speaker_name = speaker_map.get(spk, f"Speaker {spk}")
            start = utt.get("start", 0)
            transcript = utt.get("transcript", "").strip()

            if not transcript:
                continue

            # Insert timestamp marker periodically
            if start - last_timestamp >= timestamp_interval:
                mins = int(start // 60)
                secs = int(start % 60)
                lines.append(f"*[{mins:02d}:{secs:02d}]*")
                lines.append("")
                last_timestamp = start

            # New speaker block
            if speaker_name != current_speaker:
                lines.append(f"**{speaker_name}:** {transcript}")
                lines.append("")
                current_speaker = speaker_name
            else:
                lines.append(f"{transcript}")
                lines.append("")
    else:
        # Fallback: use paragraphs from the transcript
        paragraphs = (
            deepgram_response.get("results", {})
            .get("channels", [{}])[0]
            .get("alternatives", [{}])[0]
            .get("paragraphs", {})
            .get("paragraphs", [])
        )
        for para in paragraphs:
            speaker = para.get("speaker", 0)
            speaker_name = speaker_map.get(speaker, f"Speaker {speaker}")
            sentences = para.get("sentences", [])
            text = " ".join(s.get("text", "") for s in sentences)
            if text:
                start = para.get("start", 0)
                mins = int(start // 60)
                secs = int(start % 60)
                lines.append(f"**{speaker_name}** *[{mins:02d}:{secs:02d}]*: {text}")
                lines.append("")

    return "\n".join(lines)


def save_transcript(episode: dict, markdown: str) -> Path:
    """Save clean transcript markdown."""
    slug = episode["slug"]
    transcript_dir = TRANSCRIPTS_DIR / slug
    transcript_dir.mkdir(parents=True, exist_ok=True)
    transcript_path = transcript_dir / "transcript_clean.md"
    transcript_path.write_text(markdown, encoding="utf-8")
    return transcript_path


def run_pipeline(
    skip_download: bool = False,
    skip_transcribe: bool = False,
    limit: Optional[int] = None,
):
    """Run the full pipeline."""
    if not DEEPGRAM_API_KEY:
        console.print("[red]DEEPGRAM_API_KEY not found in .env[/]")
        sys.exit(1)

    # Step 1: Parse feed
    episodes = parse_feed()

    # Save episode catalog
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    catalog_path = SITE_DIR / "canonical_episode_catalog.json"
    with open(catalog_path, "w") as f:
        json.dump(episodes, f, indent=2)
    console.print(f"[green]Saved catalog: {catalog_path}[/]")

    if limit:
        episodes = episodes[:limit]
        console.print(f"[yellow]Limiting to {limit} episodes[/]")

    total = len(episodes)
    console.print(f"\n[bold]Processing {total} episodes (oldest first)[/]\n")

    for i, episode in enumerate(episodes, 1):
        slug = episode["slug"]
        transcript_path = TRANSCRIPTS_DIR / slug / "transcript_clean.md"

        console.print(f"\n[bold cyan]━━━ Episode {i}/{total}: {episode['title'][:60]} ━━━[/]")
        console.print(f"  Slug: {slug}")
        console.print(f"  Date: {episode['publish_date']}")

        # Check if already transcribed
        if transcript_path.exists() and transcript_path.stat().st_size > 500:
            console.print(f"  [green]Already transcribed, skipping[/]")
            continue

        # Step 2: Download
        if not skip_download:
            try:
                audio_path = download_episode(episode)
            except Exception as e:
                console.print(f"  [red]Download failed: {e}[/]")
                continue
        else:
            audio_path = AUDIO_DIR / f"{slug}.mp3"
            if not audio_path.exists():
                console.print(f"  [yellow]Audio not found, skipping[/]")
                continue

        # Step 3: Transcribe
        if not skip_transcribe:
            try:
                deepgram_response = transcribe_episode(episode, audio_path)
            except Exception as e:
                console.print(f"  [red]Transcription failed: {e}[/]")
                continue
        else:
            raw_path = RAW_DIR / slug / "deepgram_response.json"
            if not raw_path.exists():
                console.print(f"  [yellow]Raw response not found, skipping[/]")
                continue
            with open(raw_path) as f:
                deepgram_response = json.load(f)

        # Step 4: Build clean markdown
        markdown = build_transcript_markdown(episode, deepgram_response)
        save_path = save_transcript(episode, markdown)
        console.print(f"  [green]Saved: {save_path}[/]")

    console.print("\n[bold green]Pipeline complete![/]")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Inner Frontier transcript pipeline")
    parser.add_argument("--skip-download", action="store_true", help="Skip MP3 download")
    parser.add_argument("--skip-transcribe", action="store_true", help="Skip Deepgram transcription")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of episodes")
    args = parser.parse_args()

    run_pipeline(
        skip_download=args.skip_download,
        skip_transcribe=args.skip_transcribe,
        limit=args.limit,
    )
