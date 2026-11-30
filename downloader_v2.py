#!/usr/bin/env python3
"""
Offline Music - downloader (runs in Termux).

Searches YouTube with yt-dlp and saves tagged mp3 files into
    ~/storage/music/OfflineMusic      (= the Music/OfflineMusic folder on your phone)
The Android app then plays everything in that folder.

One-time setup in Termux:
    pkg update && pkg install python ffmpeg
    pip install yt-dlp
    termux-setup-storage              (tap Allow)

Use:
    python downloader.py              interactive search
    python downloader.py "daft punk"  search straight away
    python downloader.py https://youtube.com/watch?v=...   download one link
    python downloader.py "https://youtube.com/playlist?list=..."   download a whole playlist
    (in interactive mode you can also just paste a video or playlist link)

Keep yt-dlp fresh (YouTube changes often):   pip install -U yt-dlp
"""
import os
import shutil
import subprocess
import sys

try:
    import yt_dlp
except ImportError:
    sys.exit("yt-dlp is missing. Run:  pip install yt-dlp")

STORAGE_MUSIC = os.path.expanduser("~/storage/music")
MUSIC_DIR = os.path.join(STORAGE_MUSIC, "OfflineMusic")


def check_setup():
    if not os.path.isdir(STORAGE_MUSIC):
        sys.exit("Storage access isn't set up. Run  termux-setup-storage  (tap Allow), then try again.")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is missing. Run:  pkg install ffmpeg")
    os.makedirs(MUSIC_DIR, exist_ok=True)


def fmt_time(sec):
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


def search(query):
    opts = {"quiet": True, "extract_flat": True, "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch10:{query}", download=False)
    results = []
    for e in info.get("entries", []):
        vid = e.get("id")
        results.append({
            "title": e.get("title") or "Unknown",
            "artist": e.get("uploader") or e.get("channel") or "Unknown",
            "duration": e.get("duration"),
            "id": vid,
            "url": e.get("url") or f"https://www.youtube.com/watch?v={vid}",
        })
    return results


def already_have(video_id):
    if not video_id:
        return False
    return any(f"[{video_id}]" in name for name in os.listdir(MUSIC_DIR))


class Quiet:
    def debug(self, m): pass
    def warning(self, m): pass
    def error(self, m): print(f"\n  [yt-dlp] {m}")


def download(url, label=""):
    def hook(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if total:
                pct = int(d.get("downloaded_bytes", 0) / total * 100)
                print(f"\r  downloading {pct:3d}%", end="", flush=True)
        elif d["status"] == "finished":
            print("\r  converting to mp3...   ", end="", flush=True)

    opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(MUSIC_DIR, "%(title).80s [%(id)s].%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "logger": Quiet(),
        "progress_hooks": [hook],
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"},
            {"key": "FFmpegMetadata", "add_metadata": True},  # writes title + artist tags
        ],
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.extract_info(url, download=True)
        print(f"\r  saved: {label}            ")
        return True
    except Exception as e:
        print(f"\r  FAILED: {label} ({str(e)[:120]})")
        return False


def is_playlist_url(url):
    return "list=" in url or "/playlist" in url


def list_playlist(url):
    opts = {"quiet": True, "extract_flat": True, "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = [e for e in (info.get("entries") or []) if e and e.get("id")]
    items = []
    for e in entries:
        items.append({
            "title": e.get("title") or "Unknown",
            "id": e["id"],
            "url": e.get("url") or f"https://www.youtube.com/watch?v={e['id']}",
        })
    return info.get("title") or "playlist", items


def download_playlist(url):
    """Download every song in a YouTube playlist, skipping ones you already have."""
    try:
        name, items = list_playlist(url)
    except Exception as e:
        print(f"Couldn't read that playlist: {str(e)[:150]}")
        return 0
    if not items:
        print("No videos found (is the playlist private?).")
        return 0
    new = [it for it in items if not already_have(it["id"])]
    print(f"Playlist: {name}")
    print(f"{len(items)} videos, {len(items) - len(new)} already downloaded, {len(new)} to download.")
    if not new:
        return 0
    if input("Download them? (y/n): ").strip().lower() not in ("y", "yes"):
        return 0
    done = failed = 0
    for n, it in enumerate(new, 1):
        print(f"[{n}/{len(new)}] {it['title']}")
        if download(it["url"], it["title"]):
            done += 1
        else:
            failed += 1  # private/deleted videos are common in playlists; keep going
    print(f"\nFinished: {done} saved, {failed} failed.")
    return done


def refresh_media_index():
    # Optional: only works if the termux-api package + Termux:API app are installed.
    scan = shutil.which("termux-media-scan")
    if scan:
        subprocess.run([scan, "-r", MUSIC_DIR], capture_output=True)


def pick_and_download(results):
    for i, r in enumerate(results, 1):
        mark = "  (have it)" if already_have(r["id"]) else ""
        print(f"{i:2d}. {r['title']}  -  {r['artist']}  [{fmt_time(r['duration'])}]{mark}")
    choice = input("\nDownload which? (e.g. 1 3 5, a = all, Enter = new search): ").strip().lower()
    if not choice:
        return 0
    if choice == "a":
        picks = list(range(len(results)))
    else:
        picks = []
        for part in choice.replace(",", " ").split():
            if part.isdigit() and 1 <= int(part) <= len(results):
                picks.append(int(part) - 1)
    done = 0
    for i in picks:
        r = results[i]
        if already_have(r["id"]):
            print(f"  skipping (already downloaded): {r['title']}")
            continue
        print(f"> {r['title']}")
        done += download(r["url"], r["title"])
    return done


def main():
    check_setup()
    args = sys.argv[1:]
    if args and args[0].startswith("http"):
        if is_playlist_url(args[0]):
            download_playlist(args[0])
        else:
            download(args[0], args[0])
        refresh_media_index()
        return

    query = " ".join(args)
    print(f"Saving to {MUSIC_DIR}\n")
    while True:
        if not query:
            query = input("Search (q to quit): ").strip()
        if query.lower() in ("q", "quit", "exit"):
            break
        if query.startswith("http"):
            if is_playlist_url(query):
                download_playlist(query)
            else:
                download(query, query)
            refresh_media_index()
        elif query:
            try:
                results = search(query)
            except Exception as e:
                print(f"Search failed: {e}")
                results = []
            if results:
                if pick_and_download(results):
                    refresh_media_index()
            else:
                print("No results.")
        query = ""
        print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBye.")
