#!/usr/bin/env python3
"""Minimal, source-curated RSS/Atom reader with chronological output.

Usage examples:
  python rss_reader.py --config sources.json --once
  python rss_reader.py --config sources.json --interval 120
"""

from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from typing import Iterable


ATOM_NS = "{http://www.w3.org/2005/Atom}"


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    trust: str = "manual"
    topic: str = "general"


@dataclass(frozen=True)
class Entry:
    source_name: str
    source_trust: str
    topic: str
    title: str
    link: str
    published: dt.datetime
    uid: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Read manually selected RSS/Atom sources without ranking algorithms."
        )
    )
    parser.add_argument("--config", required=True, help="Path to source config JSON file")
    parser.add_argument(
        "--interval",
        type=int,
        default=180,
        help="Refresh interval in seconds for live mode (default: 180)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=15,
        help="HTTP timeout in seconds (default: 15)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Fetch once and exit",
    )
    parser.add_argument(
        "--newest-first",
        action="store_true",
        help="Display newest entries first (default: oldest to newest).",
    )
    parser.add_argument(
        "--show-mix",
        action="store_true",
        help="Print configured source mix by topic before fetching.",
    )
    return parser.parse_args()


def parse_datetime(raw: str | None) -> dt.datetime:
    if not raw:
        return dt.datetime.fromtimestamp(0, tz=dt.timezone.utc)

    raw = raw.strip()
    parsed = email.utils.parsedate_to_datetime(raw)
    if parsed is not None:
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)

    try:
        iso = raw.replace("Z", "+00:00")
        parsed = dt.datetime.fromisoformat(iso)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except ValueError:
        return dt.datetime.fromtimestamp(0, tz=dt.timezone.utc)


def load_sources(path: str) -> list[Source]:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, list):
        raise ValueError("Config must be a JSON array of source objects.")

    sources: list[Source] = []
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"Source at index {idx} must be an object.")
        name = str(item.get("name", "")).strip()
        url = str(item.get("url", "")).strip()
        trust = str(item.get("trust", "manual")).strip() or "manual"
        topic = str(item.get("topic", "general")).strip() or "general"
        if not name or not url:
            raise ValueError(f"Source at index {idx} needs non-empty 'name' and 'url'.")
        sources.append(Source(name=name, url=url, trust=trust, topic=topic))

    return sources


def show_mix(sources: list[Source]) -> None:
    counts = Counter(src.topic for src in sources)
    total = len(sources) or 1
    print("Configured source mix:")
    for topic, count in sorted(counts.items(), key=lambda t: t[1], reverse=True):
        percent = 100 * count / total
        print(f"- {topic}: {count} source(s) ({percent:.1f}%)")


def fetch_xml(url: str, timeout: int) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "manual-rss-reader/1.0 (+https://local)",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_feed(source: Source, xml_text: str) -> list[Entry]:
    root = ET.fromstring(xml_text)
    tag = root.tag.lower()
    if tag.endswith("rss") or tag.endswith("rdf"):
        return parse_rss(source, root)
    if root.tag == f"{ATOM_NS}feed" or tag.endswith("feed"):
        return parse_atom(source, root)
    return []


def _safe_text(node: ET.Element | None, default: str = "") -> str:
    return (node.text or default).strip() if node is not None else default


def parse_rss(source: Source, root: ET.Element) -> list[Entry]:
    channel = root.find("channel")
    items = root.findall(".//item") if channel is not None else root.findall(".//{*}item")
    entries: list[Entry] = []

    for item in items:
        title = _safe_text(item.find("title"), "(untitled)")
        link = _safe_text(item.find("link"), "")
        guid = _safe_text(item.find("guid"), "")
        pub_raw = _safe_text(item.find("pubDate"), "")
        pub_dt = parse_datetime(pub_raw)
        uid_seed = guid or link or f"{source.name}:{title}:{pub_raw}"
        uid = hashlib.sha1(uid_seed.encode("utf-8")).hexdigest()
        entries.append(
            Entry(
                source_name=source.name,
                source_trust=source.trust,
                topic=source.topic,
                title=title,
                link=link,
                published=pub_dt,
                uid=uid,
            )
        )
    return entries


def parse_atom(source: Source, root: ET.Element) -> list[Entry]:
    entries: list[Entry] = []
    for item in root.findall(f"{ATOM_NS}entry"):
        title = _safe_text(item.find(f"{ATOM_NS}title"), "(untitled)")

        link = ""
        for link_node in item.findall(f"{ATOM_NS}link"):
            href = link_node.attrib.get("href", "").strip()
            rel = link_node.attrib.get("rel", "alternate")
            if href and rel in {"alternate", ""}:
                link = href
                break
        if not link:
            first_link = item.find(f"{ATOM_NS}link")
            if first_link is not None:
                link = first_link.attrib.get("href", "").strip()

        item_id = _safe_text(item.find(f"{ATOM_NS}id"), "")
        pub_raw = _safe_text(item.find(f"{ATOM_NS}published"), "") or _safe_text(
            item.find(f"{ATOM_NS}updated"), ""
        )
        pub_dt = parse_datetime(pub_raw)
        uid_seed = item_id or link or f"{source.name}:{title}:{pub_raw}"
        uid = hashlib.sha1(uid_seed.encode("utf-8")).hexdigest()
        entries.append(
            Entry(
                source_name=source.name,
                source_trust=source.trust,
                topic=source.topic,
                title=title,
                link=link,
                published=pub_dt,
                uid=uid,
            )
        )
    return entries


def collect_entries(sources: list[Source], timeout: int) -> list[Entry]:
    all_entries: list[Entry] = []
    for source in sources:
        try:
            xml_text = fetch_xml(source.url, timeout=timeout)
            all_entries.extend(parse_feed(source, xml_text))
        except (urllib.error.URLError, TimeoutError, ET.ParseError, ValueError) as exc:
            print(f"[warn] could not read {source.name} ({source.url}): {exc}", file=sys.stderr)
    return all_entries


def display(entries: Iterable[Entry], newest_first: bool) -> None:
    sorted_entries = sorted(entries, key=lambda e: e.published, reverse=newest_first)
    for entry in sorted_entries:
        ts = entry.published.isoformat()
        print(
            f"{ts} | {entry.source_name} [{entry.source_trust}] ({entry.topic}) | {entry.title}"
        )
        if entry.link:
            print(f"  {entry.link}")


def main() -> int:
    args = parse_args()
    sources = load_sources(args.config)
    if args.show_mix:
        show_mix(sources)
    seen: set[str] = set()

    if args.once:
        entries = collect_entries(sources, timeout=args.timeout)
        display(entries, newest_first=args.newest_first)
        return 0

    print(f"Loaded {len(sources)} sources from {args.config}. Live mode every {args.interval}s.")
    while True:
        entries = collect_entries(sources, timeout=args.timeout)
        fresh = [entry for entry in entries if entry.uid not in seen]
        if fresh:
            display(fresh, newest_first=args.newest_first)
            seen.update(entry.uid for entry in fresh)
            print("-" * 80)
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
