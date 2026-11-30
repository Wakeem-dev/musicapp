#!/usr/bin/env python3
"""
One-time migration: copy the songs from the OLD app (~/musicapp) into the shared Music folder
so the Android app can see them, and write the title/artist from the old database into each
file's tags (the old app only kept them in its database).

Run in Termux:
    termux-setup-storage          (if you haven't)
    python migrate.py

Your old files are copied, not moved. Delete ~/musicapp yourself once you're happy.
"""
import os
import re
import shutil
import sqlite3
import subprocess
import sys

OLD_DIR = os.path.expanduser("~/musicapp")
OLD_DB = os.path.join(OLD_DIR, "library.db")
STORAGE_MUSIC = os.path.expanduser("~/storage/music")
DEST = os.path.join(STORAGE_MUSIC, "OfflineMusic")


def safe(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(". ")
    return name[:80] or "track"


def main():
    if not os.path.isdir(STORAGE_MUSIC):
        sys.exit("Run  termux-setup-storage  first (tap Allow), then try again.")
    if not os.path.exists(OLD_DB):
        sys.exit(f"Couldn't find the old database at {OLD_DB}")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is missing. Run:  pkg install ffmpeg")
    os.makedirs(DEST, exist_ok=True)

    conn = sqlite3.connect(OLD_DB)
    rows = conn.execute("SELECT title, artist, filepath FROM tracks").fetchall()
    conn.close()
    if not rows:
        sys.exit("The old library is empty.")

    copied = skipped = missing = 0
    for title, artist, filepath in rows:
        src = filepath
        if not (src and os.path.exists(src)):
            src = os.path.join(OLD_DIR, "downloads", os.path.basename(filepath or ""))
        if not os.path.exists(src):
            print(f"missing: {title}")
            missing += 1
            continue
        stem, ext = os.path.splitext(os.path.basename(src))
        # "[id]" in the name matches what downloader.py uses, so it won't re-download these
        dest = os.path.join(DEST, f"{safe(title or stem)} [{stem}]{ext}")
        if os.path.exists(dest):
            skipped += 1
            continue
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-map", "0:a", "-c", "copy",
               "-map_metadata", "-1", "-metadata", f"title={title or stem}",
               "-metadata", f"artist={artist or ''}", dest]
        if ext.lower() == ".mp3":
            cmd[cmd.index(dest):cmd.index(dest)] = ["-id3v2_version", "3"]
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode != 0:
            shutil.copy(src, dest)  # fall back to a plain copy (no tags)
            print(f"copied without tags: {title}")
        else:
            print(f"ok: {title}")
        copied += 1

    scan = shutil.which("termux-media-scan")
    if scan:
        subprocess.run([scan, "-r", DEST], capture_output=True)
    print(f"\nDone: {copied} copied, {skipped} already there, {missing} missing.")
    print(f"Songs are in {DEST}")


if __name__ == "__main__":
    main()
