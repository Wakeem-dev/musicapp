import os
import sqlite3
import threading
import yt_dlp
from kivy.clock import Clock

class DummyLogger:
    def debug(self, msg):
        pass

    def warning(self, msg):
        print(f"[yt-dlp warning] {msg}")

    def error(self, msg):
        print(f"[yt-dlp error] {msg}")


# The backend is the app's local data layer: it owns the SQLite database, downloaded files,
# playlist relationships, and the async search/download jobs that talk to yt-dlp.
class MusicBackend:
    def __init__(self, data_dir):
        self.music_dir = os.path.join(data_dir, "downloads")
        print(f"MusicBackend initialized with data_dir: {data_dir}, music_dir: {self.music_dir}")
        os.makedirs(self.music_dir, exist_ok=True)
        self.db_path = os.path.join(data_dir, "library.db")
        self.init_db()

    # The database is created lazily on first run, and it stores the track catalog plus the
    # many-to-many relationship between playlists and songs.
    def init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("CREATE TABLE IF NOT EXISTS tracks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, artist TEXT, filepath TEXT UNIQUE, duration INTEGER DEFAULT 180)")
        c.execute("CREATE TABLE IF NOT EXISTS playlists (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE)")
        c.execute("CREATE TABLE IF NOT EXISTS playlist_tracks (playlist_id INTEGER, track_id INTEGER, UNIQUE(playlist_id, track_id))")
        conn.commit()
        conn.close()

    def get_library(self):
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute("SELECT id, title, artist, filepath, duration FROM tracks ORDER BY id DESC").fetchall()
        conn.close()
        return [r for r in rows if os.path.exists(r[3])]

    def create_playlist(self, name):
        if name.strip():
            conn = sqlite3.connect(self.db_path)
            conn.execute("INSERT OR IGNORE INTO playlists (name) VALUES (?)", (name.strip(),))
            conn.commit()
            conn.close()

    def get_playlists(self):
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute("SELECT id, name FROM playlists ORDER BY name").fetchall()
        conn.close()
        return rows

    def get_playlist_tracks(self, playlist_id):
        conn = sqlite3.connect(self.db_path)
        q = "SELECT t.id, t.title, t.artist, t.filepath, t.duration FROM tracks t JOIN playlist_tracks pt ON t.id = pt.track_id WHERE pt.playlist_id = ?"
        rows = conn.execute(q, (playlist_id,)).fetchall()
        conn.close()
        return [r for r in rows if os.path.exists(r[3])]

    def add_to_playlist(self, playlist_id, track_id):
        conn = sqlite3.connect(self.db_path)
        conn.execute("INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id) VALUES (?, ?)", (playlist_id, track_id))
        conn.commit()
        conn.close()

    # Search work is kept off the UI thread so the Kivy app does not freeze while yt-dlp
    # reaches out to YouTube and parses search results. Results are returned back through the
    # main thread with Clock.schedule_once.
    def search_async(self, query, on_success, on_error):
        def worker():
            opts = {"quiet": True, "extract_flat": True, "skip_download": True}
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(f"ytsearch10:{query}", download=False)
                    Clock.schedule_once(lambda dt: on_success(info.get("entries", [])))
            except Exception as e:
                err_msg = str(e)
                Clock.schedule_once(lambda dt: on_error(err_msg))
        threading.Thread(target=worker, daemon=True).start()

    # Downloading is done in a background worker because the network and FFmpeg steps can take
    # several seconds. Progress callbacks fire back onto the Kivy event loop, while the final
    # database insert marks the track as available in the app's local library.
    def download_async(self, url, title, artist, duration, on_progress, on_done, on_error):
        def worker():
            def hook(d):
                if d["status"] == "downloading":
                    total = d.get("total_bytes") or d.get("total_bytes_estimate") or 1
                    pct = int((d.get("downloaded_bytes", 0) / total) * 100)
                    Clock.schedule_once(lambda dt: on_progress(pct))

            opts = {
                "format": "bestaudio/best",
                "outtmpl": os.path.join(self.music_dir, "%(id)s.%(ext)s"),
                "quiet": True,
                "no_warnings": True,
                "logger": DummyLogger(),
                "extractor_args": {"youtube": {"player_client": ["android", "web"]}},
                "progress_hooks": [hook],
                "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}],
            }


            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    filepath = os.path.join(self.music_dir, f"{info['id']}.mp3")
                    dur = int(info.get("duration") or duration)

                conn = sqlite3.connect(self.db_path)
                conn.execute("INSERT OR IGNORE INTO tracks (title, artist, filepath, duration) VALUES (?, ?, ?, ?)", (title, artist, filepath, dur))
                conn.commit()
                conn.close()
                Clock.schedule_once(lambda dt: on_done(title))
            except Exception as e:
                err_msg = str(e)
                Clock.schedule_once(lambda dt: on_error(err_msg))
        threading.Thread(target=worker, daemon=True).start()

    def delete_track(self, track_id, filepath):
        conn = sqlite3.connect(self.db_path)
        conn.execute("DELETE FROM playlist_tracks WHERE track_id = ?", (track_id,))
        conn.execute("DELETE FROM tracks WHERE id = ?", (track_id,))
        conn.commit()
        conn.close()
        if filepath and os.path.exists(filepath):
            os.remove(filepath)

    def delete_playlist(self, playlist_id):
        conn = sqlite3.connect(self.db_path)
        conn.execute("DELETE FROM playlist_tracks WHERE playlist_id = ?", (playlist_id,))
        conn.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))
        conn.commit()
        conn.close()

