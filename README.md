# Manual Trust-Based RSS Reader

This repository contains a lightweight RSS/Atom reader that is intentionally **manual-source-first**:

- You pick exactly which feeds you trust.
- No recommendation algorithms.
- No social network engagement loops.
- Output is a real-time, chronological stream.

## Quick start

1. Copy the example source list:

```bash
cp sources.example.json sources.json
```

2. Edit `sources.json` and keep only the outlets you trust.

3. Run once (snapshot):

```bash
python3 rss_reader.py --config sources.json --once
```

4. Run live (polling):

```bash
python3 rss_reader.py --config sources.json --interval 120
```

## Config format

The config file is a JSON array:

```json
[
  {
    "name": "Source label",
    "url": "https://example.com/feed.xml",
    "trust": "your tag"
  }
]
```

`trust` is optional and defaults to `manual`.

## Sorting

By default, entries are displayed oldest to newest (chronological flow). Use newest-first if you prefer:

```bash
python3 rss_reader.py --config sources.json --once --newest-first
```
