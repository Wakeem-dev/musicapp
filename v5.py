from kivy.config import Config
Config.set("input", "mouse", "mouse,multitouch_on_demand")

import json
import random
from oscpy.server import OSCThreadServer
from oscpy.client import OSCClient
from kivy.clock import Clock
from kivy.utils import platform
from kivymd.app import MDApp
from kivymd.uix.screen import MDScreen
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.list import TwoLineAvatarIconListItem, OneLineAvatarIconListItem, IconLeftWidget, IconRightWidget, MDList
from kivymd.uix.textfield import MDTextField
from kivymd.uix.button import MDRaisedButton, MDIconButton, MDFlatButton
from kivymd.uix.label import MDLabel
from kivymd.uix.tab import MDTabs, MDTabsBase
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.progressbar import MDProgressBar
from kivymd.uix.slider import MDSlider
from kivymd.uix.dialog import MDDialog
from backend import MusicBackend

if platform != "android":
    import pygame
    pygame.mixer.init()


class Tab(MDBoxLayout, MDTabsBase):
    pass


# The custom tab widget keeps every section of the app using the same base layout,
# which makes it easier to add new tabs without repeating the same styling boilerplate.
class MusicApp(MDApp):
    def build(self):
        self.is_shuffle = False
        self.repeat_song = False
        self.theme_cls.theme_style = "Dark"
        self.theme_cls.primary_palette = "Teal"
        self.backend = MusicBackend(self.user_data_dir)
        if platform == "android":
            from android.permissions import request_permissions, Permission
            request_permissions([
                Permission.POST_NOTIFICATIONS,
                Permission.WAKE_LOCK,
            ])



        self.queue = []
        self.base_queue = []
        self.current_index = -1
        self.is_playing = False
        self.track_data = []
        self.track_duration = 1
        self.seek_offset = 0
        self.is_seeking = False
        self.dialog = None

        # The app listens for playback updates from the Android-side service so the UI can
        # reflect changes like track progress, next/previous actions, and play/pause toggles.
        self.osc_client = OSCClient("127.0.0.1", 3000)
        self.osc_server = OSCThreadServer()
        self.osc_server.listen(address="127.0.0.1", port=3001, default=True)
        self.osc_server.bind(b"/progress", self.on_service_progress)
        self.osc_server.bind(b"/next", lambda: Clock.schedule_once(lambda dt: self.play_next()))
        self.osc_server.bind(b"/prev", lambda: Clock.schedule_once(lambda dt: self.play_prev()))
        self.osc_server.bind(b"/toggle", lambda: Clock.schedule_once(lambda dt: self.toggle_playback()))

        # The app is organized into a single vertical shell with three primary views:
        # the local library, playlist management, and a search/download workflow.
        root = MDScreen()
        main_layout = MDBoxLayout(orientation="vertical")
        self.tabs = MDTabs()

        # Library Tab
        self.library_tab = Tab(title="Library", orientation="vertical", padding="10dp")
        lib_scroll = MDScrollView()
        self.library_list = MDList()
        lib_scroll.add_widget(self.library_list)
        self.library_tab.add_widget(lib_scroll)

        # Playlists Tab
        self.playlist_tab = Tab(title="Playlists", orientation="vertical", padding="10dp", spacing="8dp")
        pl_top = MDBoxLayout(size_hint_y=None, height="48dp", spacing="8dp")
        self.pl_title_label = MDLabel(text="Your Playlists", bold=True)
        new_pl_btn = MDRaisedButton(text="+ New", on_release=self.show_create_playlist_dialog)
        self.back_pl_btn = MDIconButton(icon="arrow-left", opacity=0, disabled=True, on_release=lambda x: self.load_playlists())
        pl_top.add_widget(self.back_pl_btn)
        pl_top.add_widget(self.pl_title_label)
        pl_top.add_widget(new_pl_btn)
        pl_scroll = MDScrollView()
        self.playlist_list = MDList()
        pl_scroll.add_widget(self.playlist_list)
        self.playlist_tab.add_widget(pl_top)
        self.playlist_tab.add_widget(pl_scroll)
        # Search Tab
        self.search_tab = Tab(title="Search", orientation="vertical", padding="10dp", spacing="8dp")
        search_box = MDBoxLayout(size_hint_y=None, height="56dp", spacing="8dp")
        self.search_input = MDTextField(hint_text="Song or artist...", mode="rectangle")
        search_btn = MDRaisedButton(text="Search", pos_hint={"center_y": 0.5}, on_release=self.start_search)
        search_box.add_widget(self.search_input)
        search_box.add_widget(search_btn)
        self.status_label = MDLabel(text="Ready.", size_hint_y=None, height="22dp", theme_text_color="Secondary")
        self.progress_bar = MDProgressBar(value=0, size_hint_y=None, height="4dp")
        search_scroll = MDScrollView()
        self.search_list = MDList()
        search_scroll.add_widget(self.search_list)
        self.search_tab.add_widget(search_box)
        self.search_tab.add_widget(self.status_label)
        self.search_tab.add_widget(self.progress_bar)
        self.search_tab.add_widget(search_scroll)

        self.tabs.add_widget(self.library_tab)
        self.tabs.add_widget(self.playlist_tab)
        self.tabs.add_widget(self.search_tab)
        main_layout.add_widget(self.tabs)

        # Bottom Player Bar
        player_card = MDBoxLayout(orientation="vertical", size_hint_y=None, height="115dp", padding=("14dp", "6dp"), md_bg_color=(0.12, 0.12, 0.12, 1))
        self.now_playing_label = MDLabel(text="No track selected", shorten=True, bold=True, size_hint_y=None, height="24dp")

        slider_row = MDBoxLayout(size_hint_y=None, height="30dp", spacing="8dp")
        self.time_elapsed_lbl = MDLabel(text="0:00", size_hint_x=None, width="40dp", font_style="Caption")
        self.seek_slider = MDSlider(min=0, max=100, value=0)
        self.seek_slider.bind(on_touch_down=self.on_slider_down, on_touch_up=self.on_slider_up)
        self.time_total_lbl = MDLabel(text="0:00", size_hint_x=None, width="40dp", font_style="Caption")
        slider_row.add_widget(self.time_elapsed_lbl)
        slider_row.add_widget(self.seek_slider)
        slider_row.add_widget(self.time_total_lbl)


        controls_row = MDBoxLayout(size_hint_y=None, height="44dp", spacing="24dp", adaptive_width=True, pos_hint={"center_x": 0.5})

        # Save the button reference and set theme_icon_color to "Custom" so that it can be changed later
        self.repeat_btn = MDIconButton(
            icon="repeat",
            theme_icon_color="Custom",
            icon_color=(1, 1, 1, 1),
            on_release=self.toggle_repeat
        )

        controls_row.add_widget(self.repeat_btn)

        controls_row.add_widget(MDIconButton(icon="skip-previous", on_release=lambda x: self.play_prev()))
        self.play_pause_btn = MDIconButton(icon="play-circle", icon_size="36sp", on_release=self.toggle_playback)
        controls_row.add_widget(self.play_pause_btn)
        controls_row.add_widget(MDIconButton(icon="skip-next", on_release=lambda x: self.play_next()))

        # Save the button reference and set theme_icon_color to "Custom" so that it can be changed later
        self.shuffle_btn = MDIconButton(
            icon="shuffle",
            theme_icon_color="Custom",
            icon_color=(1, 1, 1, 1),
            on_release=self.toggle_shuffle
        )
        controls_row.add_widget(self.shuffle_btn)

        player_card.add_widget(self.now_playing_label)
        player_card.add_widget(slider_row)
        player_card.add_widget(controls_row)
        main_layout.add_widget(player_card)
        root.add_widget(main_layout)

        self.load_library()
        self.load_playlists()
        if platform != "android":
            Clock.schedule_interval(self.update_pc_progress, 0.5)
        return root

    def load_library(self):
        self.library_list.clear_widgets()
        tracks = self.backend.get_library()
        for idx, (tid, title, artist, filepath, dur) in enumerate(tracks):
            item = TwoLineAvatarIconListItem(
                text=title,
                secondary_text=artist or "Offline",
                on_release=lambda x, q=tracks, i=idx: self.start_queue(q, i),
            )
            item.add_widget(IconLeftWidget(icon="music-note"))
            menu_btn = IconRightWidget(
                icon="dots-vertical",
                on_release=lambda x, t_id=tid, t_title=title, fp=filepath: self.show_track_options(t_id, t_title, fp),
            )
            item.add_widget(menu_btn)
            self.library_list.add_widget(item)

    def show_track_options(self, track_id, title, filepath):
        box = MDBoxLayout(orientation="vertical", adaptive_height=True, spacing="8dp")
        box.add_widget(MDFlatButton(
            text="Add to Playlist",
            on_release=lambda x: (self.dialog.dismiss(), self.show_add_dialog(track_id)),
        ))
        box.add_widget(MDFlatButton(
            text="Delete Song",
            theme_text_color="Error",
            on_release=lambda x: self.confirm_delete_track(track_id, filepath),
        ))
        self.dialog = MDDialog(title=title, type="custom", content_cls=box)
        self.dialog.open()

    def toggle_repeat(self, *args):
        self.repeat_song = not self.repeat_song
        self.repeat_btn.icon_color = (1, 0, 0, 1) if self.repeat_song else (1, 1, 1, 1)
        print(f"Repeat mode {'enabled' if self.repeat_song else 'disabled'}.")

    def confirm_delete_track(self, track_id, filepath):
        self.backend.delete_track(track_id, filepath)
        self.dialog.dismiss()
        self.load_library()

    def show_add_dialog(self, track_id):
        playlists = self.backend.get_playlists()
        if not playlists:
            self.status_label.text = "Create a playlist first!"
            return
        box = MDBoxLayout(orientation="vertical", adaptive_height=True)
        for pid, name in playlists:
            box.add_widget(MDFlatButton(text=name, on_release=lambda x, p=pid: self._add_to_pl(p, track_id)))
        self.dialog = MDDialog(title="Add to Playlist", type="custom", content_cls=box)
        self.dialog.open()

    def load_playlists(self):
        self.pl_title_label.text = "Your Playlists"
        self.back_pl_btn.opacity = 0
        self.back_pl_btn.disabled = True
        self.playlist_list.clear_widgets()
        for pid, name in self.backend.get_playlists():
            item = OneLineAvatarIconListItem(
                text=name,
                on_release=lambda x, p=pid, n=name: self.open_playlist(p, n),
            )
            item.add_widget(IconLeftWidget(icon="playlist-music"))
            del_btn = IconRightWidget(
                icon="delete-outline",
                on_release=lambda x, p=pid: self.confirm_delete_playlist(p),
            )
            item.add_widget(del_btn)
            self.playlist_list.add_widget(item)

    def confirm_delete_playlist(self, playlist_id):
        self.backend.delete_playlist(playlist_id)
        self.load_playlists()


    def show_create_playlist_dialog(self, *args):
        field = MDTextField(hint_text="Playlist name")
        self.dialog = MDDialog(title="New Playlist", type="custom", content_cls=field, buttons=[
            MDFlatButton(text="CANCEL", on_release=lambda x: self.dialog.dismiss()),
            MDRaisedButton(text="CREATE", on_release=lambda x: self._create_pl(field.text)),
        ])
        self.dialog.open()

    def _create_pl(self, name):
        self.backend.create_playlist(name)
        self.load_playlists()
        self.dialog.dismiss()

    
    def open_playlist(self, pid, name):
        self.pl_title_label.text = name
        self.back_pl_btn.opacity = 1
        self.back_pl_btn.disabled = False
        self.playlist_list.clear_widgets()
        tracks = self.backend.get_playlist_tracks(pid)
        for idx, (tid, title, artist, filepath, dur) in enumerate(tracks):
            item = TwoLineAvatarIconListItem(text=title, secondary_text=artist or "Offline", on_release=lambda x, q=tracks, i=idx: self.start_queue(q, i))
            item.add_widget(IconLeftWidget(icon="music"))
            self.playlist_list.add_widget(item)

    

    def _add_to_pl(self, pid, tid):
        self.backend.add_to_playlist(pid, tid)
        self.dialog.dismiss()

    # Search the external catalog in the background and update the status label so the user
    # knows the app is active instead of appearing frozen while results are loading.
    def start_search(self, *args):
        q = self.search_input.text.strip()
        if q:
            self.status_label.text = f"Searching '{q}'..."
            self.search_list.clear_widgets()
            self.backend.search_async(q, self._on_search_ok, lambda e: setattr(self.status_label, "text", f"Error: {e}"))

    def _on_search_ok(self, results):
        self.status_label.text = f"Found {len(results)} tracks."
        for entry in results:
            title = entry.get("title", "Unknown")
            artist = entry.get("uploader", "Unknown")
            dur = int(entry.get("duration") or 180)
            url = entry.get("url") or f"https://youtube.com{entry.get('id')}"
            item = TwoLineAvatarIconListItem(text=title, secondary_text=artist)
            item.add_widget(IconRightWidget(icon="download", on_release=lambda x, u=url, t=title, a=artist, d=dur: self.start_download(u, t, a, d)))
            self.search_list.add_widget(item)

    # The actual YouTube download happens off-thread, while this method only triggers the
    # action and keeps the UI progress bar and status text updated as the job runs.
    def start_download(self, url, title, artist, dur):
        self.status_label.text = f"Downloading: {title}..."
        self.progress_bar.value = 5
        self.backend.download_async(url, title, artist, dur, lambda p: setattr(self.progress_bar, "value", p), self._on_dl_ok, lambda e: setattr(self.status_label, "text", f"Failed: {e}"))

    def _on_dl_ok(self, title):
        self.progress_bar.value = 100
        self.status_label.text = f"Saved: {title}"
        self.load_library()

    def init_track_data(self, song_list):
        self.track_data = []
        for track in song_list:
            title = track[1] if isinstance(track, tuple) else track
            self.track_data.append([title, random.randint(800, 1000), 10])

    def update_track_weights(self):
        for track in self.track_data:
            turns = track[2]
            if turns == 0:
                track[1] = 0
            elif turns == 1:
                track[1] = random.randint(50, 150)
            elif turns == 2:
                track[1] = random.randint(300, 500)
            else:
                track[1] = random.randint(800, 1000)

    def shuffle_track_queue(self, track_list, batch_size=None):
        if not self.is_shuffle or not track_list:
            return list(track_list)

        if batch_size is None:
            batch_size = len(track_list)

        if not self.track_data or [track[1] for track in self.track_data] != [t[1] for t in track_list]:
            self.init_track_data(track_list)
        else:
            self.update_track_weights()

        available_tracks = [track[:] for track in self.track_data]
        shuffled_tracks = []

        for _ in range(min(batch_size, len(available_tracks))):
            weights = [track[1] for track in available_tracks]
            if sum(weights) == 0:
                chosen_track = random.choice(available_tracks)
            else:
                chosen_track = random.choices(available_tracks, weights=weights, k=1)[0]

            shuffled_tracks.append(self._find_track_by_title(track_list, chosen_track[0]))
            available_tracks.remove(chosen_track)

        for track in self.track_data:
            if track[0] in [item[1] for item in shuffled_tracks]:
                track[2] = 0
            else:
                track[2] += 1

        return shuffled_tracks

    def _find_track_by_title(self, track_list, title):
        for track in track_list:
            if track[1] == title:
                return track
        return track_list[0]

    def start_queue(self, queue, index):
        self.base_queue = list(queue)
        self.queue = self.shuffle_track_queue(self.base_queue, batch_size=len(self.base_queue))
        selected_title = self.base_queue[index][1] if 0 <= index < len(self.base_queue) else None
        if selected_title is not None:
            self.current_index = next((i for i, track in enumerate(self.queue) if track[1] == selected_title), 0)
        else:
            self.current_index = 0
        print(f"queue loaded with tracks: {[t[1] for t in self.queue]}")
        self.play_current()


    def toggle_shuffle(self, *args):
        self.is_shuffle = not self.is_shuffle
        self.shuffle_btn.icon_color = (1, 0, 0, 1) if self.is_shuffle else (1, 1, 1, 1)
        print(f"Shuffle mode {'enabled' if self.is_shuffle else 'disabled'}.")

        if not self.base_queue:
            return

        current_title = self.queue[self.current_index][1] if 0 <= self.current_index < len(self.queue) else None
        self.queue = self.shuffle_track_queue(self.base_queue, batch_size=len(self.base_queue)) if self.is_shuffle else list(self.base_queue)
        self.current_index = 0 if current_title is None else next((i for i, track in enumerate(self.queue) if track[1] == current_title), 0)
        self.play_current()



    # Load the selected track into the player, update the labels and seek slider to match the
    # new song, and delegate playback to the platform-specific audio backend.
    def play_current(self):
        if not (0 <= self.current_index < len(self.queue)):
            return
        tid, title, artist, filepath, duration = self.queue[self.current_index]
        self.now_playing_label.text = f"{title} - {artist}"
        self.track_duration = max(duration, 1)
        self.seek_offset = 0
        self.time_total_lbl.text = self.format_time(self.track_duration)
        self.seek_slider.max = self.track_duration
        self.seek_slider.value = 0
        self.is_playing = True
        self.play_pause_btn.icon = "pause-circle"

        if platform == "android":
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            service = autoclass("org.musicapp.offlineplayer.ServiceMusicservice")
            service.start(PythonActivity.mActivity, json.dumps({"filepath": filepath, "title": title, "artist": artist}))
        else:
            pygame.mixer.music.load(filepath)
            pygame.mixer.music.play()

    def play_next(self):
        if self.repeat_song:
            self.play_current()
            return
        if self.queue:
            self.current_index = (self.current_index + 1) % len(self.queue)
            self.play_current()

    def play_prev(self):
        if self.repeat_song:
            self.play_current()
            return
        if self.queue:
            self.current_index = (self.current_index - 1) % len(self.queue)
            self.play_current()

    def toggle_playback(self, *args):
        if self.current_index < 0:
            return
        self.is_playing = not self.is_playing
        self.play_pause_btn.icon = "pause-circle" if self.is_playing else "play-circle"
        if platform == "android":
            self.osc_client.send_message(b"/toggle", [])
        else:
            pygame.mixer.music.unpause() if self.is_playing else pygame.mixer.music.pause()

    def on_slider_down(self, slider, touch):
        if slider.collide_point(*touch.pos):
            self.is_seeking = True

    def on_slider_up(self, slider, touch):
        if self.is_seeking:
            self.is_seeking = False
            sec = int(slider.value)
            if platform == "android":
                self.osc_client.send_message(b"/seek", [sec * 1000])
            else:
                self.seek_offset = sec
                pygame.mixer.music.play(start=sec)

    def on_service_progress(self, pos_ms, dur_ms):
        def update(dt):
            if not self.is_seeking and dur_ms > 0:
                sec, dur = pos_ms // 1000, dur_ms // 1000
                self.seek_slider.max = dur
                self.seek_slider.value = sec
                self.time_elapsed_lbl.text = self.format_time(sec)
                self.time_total_lbl.text = self.format_time(dur)
        Clock.schedule_once(update)

    def update_pc_progress(self, dt):
        if not self.is_playing or self.is_seeking:
            return

        if not pygame.mixer.music.get_busy():
            self.play_next()
            return

        pos = self.seek_offset + pygame.mixer.music.get_pos() // 1000
        if pos >= 0:
            self.seek_slider.value = min(pos, self.track_duration)
            self.time_elapsed_lbl.text = self.format_time(pos)

    def format_time(self, seconds):
        m, s = divmod(int(seconds), 60)
        return f"{m}:{s:02d}"


if __name__ == "__main__":
    MusicApp().run()
