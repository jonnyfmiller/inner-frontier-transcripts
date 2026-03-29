#!/usr/bin/env python3
"""Build site catalog files and theme taxonomy from episode metadata and transcripts."""

import csv
import json
from pathlib import Path

import yaml
from rich.console import Console

console = Console()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = PROJECT_ROOT / "data" / "site"
TRANSCRIPTS_DIR = PROJECT_ROOT / "data" / "transcripts"


def load_catalog() -> list[dict]:
    """Load the canonical episode catalog."""
    catalog_path = SITE_DIR / "canonical_episode_catalog.json"
    with open(catalog_path) as f:
        return json.load(f)


def build_csv(episodes: list[dict]):
    """Build CSV version of the catalog."""
    csv_path = SITE_DIR / "canonical_episode_catalog.csv"
    fieldnames = [
        "episode_number", "title", "publish_date", "slug", "host", "guests",
        "primary_theme", "themes", "duration_seconds", "audio_url", "episode_url",
        "summary",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for ep in episodes:
            row = dict(ep)
            row["guests"] = ", ".join(ep.get("guests", []))
            row["themes"] = ", ".join(ep.get("themes", []))
            writer.writerow(row)
    console.print(f"[green]Saved: {csv_path}[/]")


def build_episode_summary_list(episodes: list[dict]):
    """Build browseable markdown list of all episodes."""
    md_path = SITE_DIR / "episode_summary_list.md"
    lines = ["# Inner Frontier Podcast - Episode List", ""]
    lines.append(f"**{len(episodes)} episodes** | Host: Jonny Miller")
    lines.append("")
    lines.append("---")
    lines.append("")

    for ep in reversed(episodes):  # Newest first for browsing
        ep_num = ep.get("episode_number", "?")
        title = ep.get("title", "Untitled")
        date = ep.get("publish_date", "")
        guest = ", ".join(ep.get("guests", []))
        theme = ep.get("primary_theme", "")
        duration = ep.get("duration_seconds", 0)
        mins = duration // 60 if duration else 0
        slug = ep.get("slug", "")

        # Check if transcript exists
        transcript_exists = (TRANSCRIPTS_DIR / slug / "transcript_clean.md").exists()
        transcript_badge = "Transcript" if transcript_exists else ""

        lines.append(f"### #{ep_num}: {title}")
        lines.append("")
        meta_parts = [f"**Date:** {date}"]
        if guest:
            meta_parts.append(f"**Guest:** {guest}")
        if mins:
            meta_parts.append(f"**Duration:** {mins} min")
        meta_parts.append(f"**Theme:** {theme}")
        if transcript_badge:
            meta_parts.append(f"[{transcript_badge}](../transcripts/{slug}/transcript_clean.md)")
        lines.append(" | ".join(meta_parts))
        lines.append("")

        # First 200 chars of summary
        summary = ep.get("summary", "")
        if summary:
            lines.append(f"> {summary[:200]}...")
        lines.append("")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    console.print(f"[green]Saved: {md_path}[/]")


def build_theme_taxonomy(episodes: list[dict]):
    """Build theme taxonomy JSON and markdown."""
    # Group episodes by theme
    themes = {}
    for ep in episodes:
        for theme in ep.get("themes", []):
            if theme not in themes:
                themes[theme] = []
            themes[theme].append({
                "episode_number": ep.get("episode_number"),
                "title": ep.get("title"),
                "slug": ep.get("slug"),
                "publish_date": ep.get("publish_date"),
                "guests": ep.get("guests", []),
                "is_primary": theme == ep.get("primary_theme"),
            })

    # Sort episodes within each theme by date
    for theme in themes:
        themes[theme].sort(key=lambda e: e.get("publish_date", ""))

    # Save JSON
    json_path = SITE_DIR / "theme_taxonomy.json"
    with open(json_path, "w") as f:
        json.dump(themes, f, indent=2)
    console.print(f"[green]Saved: {json_path}[/]")

    # Save Markdown
    md_path = SITE_DIR / "theme_taxonomy.md"
    lines = ["# Inner Frontier Podcast - Theme Taxonomy", ""]
    lines.append(f"**{len(episodes)} episodes** across **{len(themes)} themes**")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Table of contents
    lines.append("## Themes")
    lines.append("")
    for theme in sorted(themes.keys()):
        count = len(themes[theme])
        anchor = theme.lower().replace(" ", "-").replace("&", "").replace(",", "").replace("  ", "-")
        lines.append(f"- [{theme}](#{anchor}) ({count} episodes)")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Theme sections
    for theme in sorted(themes.keys()):
        eps = themes[theme]
        lines.append(f"## {theme}")
        lines.append("")
        lines.append(f"*{len(eps)} episodes*")
        lines.append("")

        for ep in eps:
            ep_num = ep.get("episode_number", "?")
            title = ep.get("title", "")
            date = ep.get("publish_date", "")
            guests = ", ".join(ep.get("guests", []))
            primary = " (primary)" if ep.get("is_primary") else ""
            slug = ep.get("slug", "")

            guest_str = f" -- {guests}" if guests else ""
            transcript_link = f"[transcript](../transcripts/{slug}/transcript_clean.md)"
            lines.append(f"- **#{ep_num}** {title}{guest_str} ({date}) {transcript_link}{primary}")

        lines.append("")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    console.print(f"[green]Saved: {md_path}[/]")


def main():
    """Build all site catalog files."""
    console.print("[bold blue]Building site catalog and theme taxonomy...[/]")

    episodes = load_catalog()
    console.print(f"Loaded {len(episodes)} episodes from catalog")

    build_csv(episodes)
    build_episode_summary_list(episodes)
    build_theme_taxonomy(episodes)

    console.print("\n[bold green]Site catalog build complete![/]")


if __name__ == "__main__":
    main()
