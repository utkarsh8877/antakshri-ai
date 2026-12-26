"""Find a 30-second iTunes preview for each song in backend/songs.txt.

Run from the repo root after editing the song list:  python tools/fetch_previews.py
Only new songs are looked up. Pass --all to refresh every song.
"""
import json
import re
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.songbank import PREVIEWS_FILE, _loose, load_songs, song_key  # noqa: E402

UNWANTED = re.compile(r"remix|lo-?fi|slowed|reverb|karaoke|instrumental|cover|mashup|trance|8d|dj |trap|ringtone|tribute|sped|flute|piano|unplugged|reprise|sad version|party mix", re.I)
OPEN_SOURCES = re.compile(r"folk|bhajan|garba|classic|state song|party song|tagore", re.I)


def score(song, item):
    if not item.get("previewUrl") or item.get("kind") != "song":
        return 0
    track, album, artist = item["trackName"], item.get("collectionName", ""), item["artistName"]
    if UNWANTED.search(f"{track} {album}"):
        return 0
    title = _loose(song.title)
    name = _loose(re.sub(r"[(\[].*|\s[-|].*", "", track))
    likeness = SequenceMatcher(None, title, name).ratio()
    if name.startswith(title) or (title.startswith(name) and len(name) >= 6):
        likeness = max(likeness, 0.9)
    if likeness < 0.8:
        return 0
    everything = _loose(f"{track} {album} {artist}").split()
    source = [w for w in _loose(song.source).split() if len(w) > 2 or w.isdigit()]
    from_source = any(w in everything for w in source)
    if not from_source and not OPEN_SOURCES.search(song.source):
        return 0
    return likeness + from_source


def search(http, term):
    for wait in (0, 20, 60):
        time.sleep(wait)
        res = http.get(
            "https://itunes.apple.com/search",
            params={"term": term, "country": "IN", "media": "music", "entity": "song", "limit": 15},
        )
        if res.status_code == 200:
            return res.json()["results"]
    raise SystemExit(f"iTunes keeps refusing requests (HTTP {res.status_code}). Run this again later.")


def main():
    previews = {}
    if PREVIEWS_FILE.exists() and "--all" not in sys.argv:
        previews = json.loads(PREVIEWS_FILE.read_text(encoding="utf-8"))
    missing = []
    with httpx.Client(timeout=20) as http:
        for song in load_songs():
            if song_key(song) in previews:
                continue
            best = None
            for term in (f"{song.title} {song.source}", song.title):
                results = search(http, term)
                best = max(results, key=lambda i: score(song, i), default=None)
                time.sleep(1.2)
                if best and score(song, best):
                    break
                best = None
            if not best:
                missing.append(f"{song.title} ({song.language})")
                continue
            previews[song_key(song)] = {
                "url": best["previewUrl"],
                "artwork": best["artworkUrl100"].replace("100x100", "300x300"),
                "artist": best["artistName"],
                "track": best["trackName"],
                "link": best["trackViewUrl"],
            }
            PREVIEWS_FILE.write_text(json.dumps(previews, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{len(previews)} previews saved. No preview for {len(missing)}: {', '.join(missing)}")


if __name__ == "__main__":
    main()
