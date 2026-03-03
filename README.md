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

3. Show the configured topic mix:

```bash
python3 rss_reader.py --config sources.json --show-mix --once
```

4. Run once (snapshot):

```bash
python3 rss_reader.py --config sources.json --once
```

5. Run live (polling):

```bash
python3 rss_reader.py --config sources.json --interval 120
```

## Geopolitics-heavy default mix

`sources.example.json` is tuned for a politics-first workflow by **source count**:

- ~71% geopolitics + domestic politics (10 of 14 sources)
- ~14% tech (2 of 14 sources)
- ~14% finance (2 of 14 sources)

If you want an exact 70/15/15 split, adjust source counts or duplicate trusted niche feeds in underrepresented topics.

## Config format

The config file is a JSON array:

```json
[
  {
    "name": "Source label",
    "url": "https://example.com/feed.xml",
    "trust": "your trust tag",
    "topic": "geopolitics"
  }
]
```

- `trust` is optional and defaults to `manual`.
- `topic` is optional and defaults to `general`.

## Sorting

By default, entries are displayed oldest to newest (chronological flow). Use newest-first if you prefer:

```bash
python3 rss_reader.py --config sources.json --once --newest-first
```
