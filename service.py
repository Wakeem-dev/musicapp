import os
import json
import time
from oscpy.server import OSCThreadServer
from oscpy.client import OSCClient
from jnius import autoclass, PythonJavaClass, java_method

PythonService = autoclass("org.kivy.android.PythonService")
MediaPlayer = autoclass("android.media.MediaPlayer")
PowerManager = autoclass("android.os.PowerManager")
Context = autoclass("android.content.Context")
Intent = autoclass("android.content.Intent")
IntentFilter = autoclass("android.content.IntentFilter")
PendingIntent = autoclass("android.app.PendingIntent")
NotificationBuilder = autoclass("android.app.Notification$Builder")
NotificationAction = autoclass("android.app.Notification$Action$Builder")
NotificationChannel = autoclass("android.app.NotificationChannel")
NotificationManager = autoclass("android.app.NotificationManager")
BuildVersion = autoclass("android.os.Build$VERSION")

service = PythonService.mService
context = service.getApplicationContext()

player = MediaPlayer()
# Keeps the CPU awake while the screen is turned off
player.setWakeMode(context, PowerManager.PARTIAL_WAKE_LOCK)

# Two-way communication with main.py
osc_client = OSCClient("127.0.0.1", 3001)
osc_server = OSCThreadServer()
osc_server.listen(address="127.0.0.1", port=3000, default=True)

current_title = "Offline Track"
current_artist = "Music App"


# --- AUTO-ADVANCE WHEN SONG ENDS ---
class CompletionListener(PythonJavaClass):
    __javainterfaces__ = ["android/media/MediaPlayer$OnCompletionListener"]
    __javacontext__ = "app"

    @java_method("(Landroid/media/MediaPlayer;)V")
    def onCompletion(self, mp):
        osc_client.send_message(b"/next", [])


completion_listener = CompletionListener()
player.setOnCompletionListener(completion_listener)


# --- LOCK-SCREEN MEDIA NOTIFICATION CONTROLS ---
class MediaButtonReceiver(PythonJavaClass):
    __javainterfaces__ = ["android/content/BroadcastReceiver"]
    __javacontext__ = "app"

    @java_method("(Landroid/content/Context;Landroid/content/Intent;)V")
    def onReceive(self, ctx, intent):
        action = intent.getAction()
        if action == "ACTION_TOGGLE":
            toggle_play()
        elif action == "ACTION_NEXT":
            osc_client.send_message(b"/next", [])
        elif action == "ACTION_PREV":
            osc_client.send_message(b"/prev", [])


receiver = MediaButtonReceiver()
intent_filter = IntentFilter()
intent_filter.addAction("ACTION_TOGGLE")
intent_filter.addAction("ACTION_NEXT")
intent_filter.addAction("ACTION_PREV")
if BuildVersion.SDK_INT >= 33:
    context.registerReceiver(receiver, intent_filter, 4)  # 4 = Context.RECEIVER_NOT_EXPORTED
else:
    context.registerReceiver(receiver, intent_filter)



def make_pending_intent(action_str, req_code):
    intent = Intent(action_str)
    flags = PendingIntent.FLAG_UPDATE_CURRENT | 67108864  # FLAG_IMMUTABLE
    return PendingIntent.getBroadcast(context, req_code, intent, flags)


def update_notification():
    channel_id = "offline_music_controls"
    if BuildVersion.SDK_INT >= 26:
        nm = service.getSystemService(Context.NOTIFICATION_SERVICE)
        channel = NotificationChannel(channel_id, "Music Controls", NotificationManager.IMPORTANCE_LOW)
        nm.createNotificationChannel(channel)
        builder = NotificationBuilder(service, channel_id)
    else:
        builder = NotificationBuilder(service)

    play_pause_label = "Pause" if player.isPlaying() else "Play"
    icon = service.getApplicationInfo().icon

    prev_action = NotificationAction(icon, "Prev", make_pending_intent("ACTION_PREV", 1)).build()
    toggle_action = NotificationAction(icon, play_pause_label, make_pending_intent("ACTION_TOGGLE", 2)).build()
    next_action = NotificationAction(icon, "Next", make_pending_intent("ACTION_NEXT", 3)).build()

    builder.setContentTitle(current_title)
    builder.setContentText(current_artist)
    builder.setSmallIcon(icon)
    builder.setOngoing(True)
    builder.addAction(prev_action)
    builder.addAction(toggle_action)
    builder.addAction(next_action)

    # Promotes service to foreground so Android never kills it during sleep
    service.startForeground(101, builder.build())


def toggle_play():
    if player.isPlaying():
        player.pause()
    else:
        player.start()
    update_notification()
    osc_client.send_message(b"/toggle", [])


def seek_to(ms):
    player.seekTo(int(ms))


osc_server.bind(b"/toggle", toggle_play)
osc_server.bind(b"/seek", seek_to)

# Load track sent from main.py
argument = os.environ.get("PYTHON_SERVICE_ARGUMENT", "{}")
data = json.loads(argument)
filepath = data.get("filepath")
current_title = data.get("title", "Offline Track")
current_artist = data.get("artist", "Music App")

if filepath:
    player.reset()
    player.setDataSource(filepath)
    player.prepare()
    # Deliberately ignores AudioFocus so incoming phone calls do not pause playback
    player.start()
    update_notification()

# Stream real-time progress back to UI slider
while True:
    if player.isPlaying():
        osc_client.send_message(b"/progress", [player.getCurrentPosition(), player.getDuration()])
    time.sleep(0.5)
