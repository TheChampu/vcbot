
import asyncio
import os
import re
import traceback
from contextlib import suppress
from time import time
from traceback import format_exc
from urllib.parse import quote
import httpx

# ──────────────────────────────────────────────────────────────────────────────
# PyTgCalls v3 — (py-tgcalls >= 2.0 ships v3 API)
# ──────────────────────────────────────────────────────────────────────────────
import sys
import pyrogram
import pyrogram.errors

if not hasattr(pyrogram.errors, "GroupcallForbidden"):
    class GroupcallForbidden(Exception):
        pass
    pyrogram.errors.GroupcallForbidden = GroupcallForbidden
    sys.modules["pyrogram.errors"].GroupcallForbidden = GroupcallForbidden

from pyChampu import HNDLR, SUDO_HNDLR, LOGS, asst, udB, vcClient
from telethon.errors.rpcerrorlist import (
    ParticipantJoinMissingError,
    ChatSendMediaForbiddenError,
)

PyTgCalls    = None
MediaStream  = None
AudioQuality = None
VideoQuality = None
StreamEnded  = None

try:
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())
    import ntgcalls
    if hasattr(ntgcalls, "MediaSource"):
        if not hasattr(ntgcalls.MediaSource, "Shell"):
            ntgcalls.MediaSource.Shell = getattr(ntgcalls.MediaSource, "SHELL", None)
        if not hasattr(ntgcalls.MediaSource, "File"):
            ntgcalls.MediaSource.File = getattr(ntgcalls.MediaSource, "FILE", None)
        if not hasattr(ntgcalls.MediaSource, "Device"):
            ntgcalls.MediaSource.Device = getattr(ntgcalls.MediaSource, "DEVICE", None)
        if not hasattr(ntgcalls, "InputMode"):
            ntgcalls.InputMode = ntgcalls.MediaSource
    elif not hasattr(ntgcalls, "InputMode"):
        ntgcalls.InputMode = getattr(ntgcalls, "StreamMode", None)
except Exception:
    pass

try:
    from pytgcalls import PyTgCalls
    from pytgcalls.types import MediaStream, AudioQuality, VideoQuality, StreamEnded
    if MediaStream is not None:
        if hasattr(MediaStream, "Flags"):
            for attr in ("AUTO_DETECT", "IGNORE", "REQUIRED"):
                val = getattr(MediaStream.Flags, attr, None)
                if val is not None and not hasattr(MediaStream, attr):
                    setattr(MediaStream, attr, val)
        else:
            MediaStream.Flags = MediaStream

        # Ensure fallback integer values exist in both places
        if not hasattr(MediaStream, "AUTO_DETECT"):
            MediaStream.AUTO_DETECT = 1
        if not hasattr(MediaStream, "IGNORE"):
            MediaStream.IGNORE = 2
        if not hasattr(MediaStream, "REQUIRED"):
            MediaStream.REQUIRED = 4
        if not hasattr(MediaStream.Flags, "AUTO_DETECT"):
            MediaStream.Flags.AUTO_DETECT = 1
        if not hasattr(MediaStream.Flags, "IGNORE"):
            MediaStream.Flags.IGNORE = 2
        if not hasattr(MediaStream.Flags, "REQUIRED"):
            MediaStream.Flags.REQUIRED = 4

    if PyTgCalls is not None:
        if not hasattr(PyTgCalls, "play") and hasattr(PyTgCalls, "join_group_call"):
            PyTgCalls.play = PyTgCalls.join_group_call
        if not hasattr(PyTgCalls, "leave_call") and hasattr(PyTgCalls, "leave_group_call"):
            PyTgCalls.leave_call = PyTgCalls.leave_group_call
        if not hasattr(PyTgCalls, "mute") and hasattr(PyTgCalls, "mute_stream"):
            PyTgCalls.mute = PyTgCalls.mute_stream
        if not hasattr(PyTgCalls, "unmute") and hasattr(PyTgCalls, "unmute_stream"):
            PyTgCalls.unmute = PyTgCalls.unmute_stream
        if not hasattr(PyTgCalls, "pause") and hasattr(PyTgCalls, "pause_stream"):
            PyTgCalls.pause = PyTgCalls.pause_stream
        if not hasattr(PyTgCalls, "resume") and hasattr(PyTgCalls, "resume_stream"):
            PyTgCalls.resume = PyTgCalls.resume_stream
    LOGS.info("PyTgCalls v3 API loaded successfully.")
except ImportError as _imp_err:
    LOGS.error(f"Failed to import PyTgCalls: {_imp_err}")

NoActiveGroupCall = Exception
NotInCallError    = Exception
GroupCallNotFoundError = Exception
try:
    from pytgcalls.exceptions import NoActiveGroupCall, NotInCallError
    GroupCallNotFoundError = NoActiveGroupCall
except ImportError:
    try:
        from pytgcalls.exceptions import NoActiveGroupCall
        NotInCallError = NoActiveGroupCall
        GroupCallNotFoundError = NoActiveGroupCall
    except ImportError:
        pass

from pyChampu._misc._decorators import compile_pattern
from pyChampu.fns.helper import (
    bash,
    downloader,
    inline_mention,
    mediainfo,
    time_formatter,
)
from pyChampu.fns.admins import admin_check
from pyChampu.fns.tools import is_url_ok
from pyChampu.fns.ytdl import get_videos_link
from pyChampu._misc import owner_and_sudos, sudoers
from pyChampu._misc._assistant import in_pattern
from pyChampu._misc._wrappers import eod, eor
from pyChampu.version import __version__ as UltVer
from telethon import events
from telethon.tl import functions, types
from telethon.utils import get_display_name

# Backward-compat alias
GroupCallNotFoundError = NoActiveGroupCall

try:
    from yt_dlp import YoutubeDL
except ImportError:
    YoutubeDL = None
    LOGS.warning("'yt-dlp' not found — YouTube downloads will fail.")

try:
    from youtubesearchpython import VideosSearch
except ImportError:
    VideosSearch = None

from strings import get_string

# ──────────────────────────────────────────────────────────────────────────────
# YouTube API constants
# ──────────────────────────────────────────────────────────────────────────────
API_URL = (
    os.environ.get("SHRUTI_API_URL")
    or os.environ.get("YT_API_URL")
    or udB.get_key("SHRUTI_API_URL")
    or udB.get_key("YT_API_URL")
    or "https://api.shrutibots.in"
)
API_KEY = (
    os.environ.get("SHRUTI_API_KEY")
    or os.environ.get("YT_API_KEY")
    or udB.get_key("SHRUTI_API_KEY")
    or udB.get_key("YT_API_KEY")
    or "ShrutiBotsCCUtPklIdSHkFf6oRpDU"
)

# ──────────────────────────────────────────────────────────────────────────────
# Global state
# ──────────────────────────────────────────────────────────────────────────────
asstUserName = getattr(getattr(asst, "me", None), "username", None)
LOG_CHANNEL  = udB.get_key("LOG_CHANNEL")

ACTIVE_CALLS: list = []           # chat_ids currently in a voice call
VC_QUEUE:     dict = {}           # {chat_id: {pos: {song, title, link, …}}}
MSGID_CACHE:  dict = {}           # {chat_id: Message} — current "now playing" msg
VIDEO_ON:     dict = {}           # {chat_id: GroupCallWrapper} — active video chats
CLIENTS:      dict = {}           # {chat_id: GroupCallWrapper}

VC_PLAYOUT_CALLBACKS: dict = {}   # {chat_id: async callback(call, source, mtype)}
VC_STREAM_FILES:      dict = {}   # {chat_id: current_file_path}
VC_STREAM_START_TIME: dict = {}   # {chat_id: float_timestamp}
_VC_API_COOLDOWN_UNTIL: dict = {}
_VC_API_COOLDOWN_SECONDS: int = 600

import wave

SILENCE_FILE = "etc/silence.wav"


def _ensure_silence_file() -> str:
    """Ensure a 1-second valid silent WAV audio file exists and return its file path."""
    path = SILENCE_FILE
    if os.path.isfile(path) and os.path.getsize(path) > 44:
        return path
    os.makedirs("etc", exist_ok=True)
    try:
        with wave.open(path, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(48000)
            wf.writeframes(b"\x00" * (48000 * 2 * 2))
    except Exception as e:
        LOGS.exception(f"Error creating silence.wav: {e}")
    return path

# ──────────────────────────────────────────────────────────────────────────────
# Initialise PyTgCalls client (Native Pyrogram Backend)
# ──────────────────────────────────────────────────────────────────────────────
pytgcalls_clients = {}
pyro_vc_clients = {}
pytgcalls_client = None
pyro_vc_client = None

if PyTgCalls is not None:
    try:
        from pyChampu.configs import Var
        from assistant.vcsession_manager import get_vc_sessions_db
        from pyChampu import ChampuClient

        sessions = get_vc_sessions_db()

        # If VC_SESSION string is set, ensure it exists in sessions
        vc_session_str = udB.get_key("VC_SESSION")
        if vc_session_str and "acc1" not in sessions:
            sessions["acc1"] = {
                "session": vc_session_str,
                "name": "Default VC Assistant",
                "enabled": True,
            }

        def _safe_start_sync_client(client_obj):
            if client_obj is None:
                return
            try:
                import inspect
                res = client_obj.start()
                if inspect.iscoroutine(res):
                    try:
                        loop = asyncio.get_event_loop()
                    except RuntimeError:
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                    if loop.is_running():
                        asyncio.create_task(res)
                    else:
                        loop.run_until_complete(res)
            except Exception as e:
                if "already started" not in str(e).lower() and "already running" not in str(e).lower():
                    raise

        for acc_id, acc_data in list(sessions.items()):
            session_str = acc_data.get("session")
            if not session_str or session_str == getattr(Var, "SESSION", None):
                continue

            p_client = ChampuClient(
                session=f"vc_assistant_{acc_id}",
                session_string=session_str,
                api_id=Var.API_ID,
                api_hash=Var.API_HASH,
                in_memory=True,
            )
            try:
                p_client.start()
                tg_client = PyTgCalls(p_client)
                _safe_start_sync_client(tg_client)
                pyro_vc_clients[acc_id] = p_client
                pytgcalls_clients[acc_id] = tg_client
                LOGS.info(f"PyTgCalls multi-client [{acc_id}] started successfully.")
            except Exception as _p_err:
                LOGS.warning(f"PyTgCalls init note for [{acc_id}]: {_p_err}")

        # Always register main client if vcClient is available so multi-account pooling is active
        if vcClient is not None and "main" not in pytgcalls_clients:
            try:
                main_tg = PyTgCalls(vcClient)
                _safe_start_sync_client(main_tg)
                pytgcalls_clients["main"] = main_tg
                pyro_vc_clients["main"] = vcClient
                LOGS.info("PyTgCalls main client started successfully.")
            except Exception as _main_err:
                LOGS.warning(f"PyTgCalls main client start note: {_main_err}")

        # Set default pyro_vc_client and pytgcalls_client for backward compatibility
        if "acc1" in pytgcalls_clients:
            pytgcalls_client = pytgcalls_clients["acc1"]
            pyro_vc_client = pyro_vc_clients.get("acc1")
        elif "main" in pytgcalls_clients:
            pytgcalls_client = pytgcalls_clients["main"]
            pyro_vc_client = pyro_vc_clients.get("main")
        elif pytgcalls_clients:
            first_key = list(pytgcalls_clients.keys())[0]
            pytgcalls_client = pytgcalls_clients[first_key]
            pyro_vc_client = pyro_vc_clients.get(first_key)
        elif vcClient is not None:
            try:
                pytgcalls_client = PyTgCalls(vcClient)
                _safe_start_sync_client(pytgcalls_client)
            except Exception as _fallback_err:
                LOGS.warning(f"PyTgCalls main fallback start note: {_fallback_err}")

    except Exception as _pytgcalls_err:
        LOGS.exception(f"PyTgCalls multi-client pool start note: {_pytgcalls_err}")


async def get_best_vc_client(chat_id, purpose="music", exclude_client=None):
    """
    Dynamically picks the best VC client for a group chat based on configured roles and group presence:
    1. Checks enabled VC Assistant accounts (acc1, acc2...).
    2. Prioritizes accounts whose assigned role matches 'purpose' (or 'auto').
    3. If an enabled account is a member of chat_id -> uses its PyTgCalls client.
    4. If no enabled assistant is in chat_id or toggled OFF -> uses Main Account PyTgCalls client.
    If exclude_client is specified, ensures the returned client is NOT equal to exclude_client.
    """
    if not isinstance(purpose, str):
        exclude_client = purpose
        purpose = "music"

    try:
        from assistant.vcsession_manager import get_vc_sessions_db, get_main_account_config
        sessions = get_vc_sessions_db()
        main_cfg = get_main_account_config()

        # Prioritize matching role first, then auto-dynamic
        for target_role in [purpose, "auto"]:
            for acc_id, acc_data in sessions.items():
                if not acc_data.get("enabled", True):
                    continue
                acc_role = acc_data.get("role", "auto")
                if acc_role == "standby":
                    continue
                if target_role != "auto" and acc_role != target_role:
                    continue

                tg_call = pytgcalls_clients.get(acc_id)
                p_client = pyro_vc_clients.get(acc_id)

                if tg_call and p_client:
                    if exclude_client is not None and (tg_call is exclude_client or tg_call == exclude_client):
                        continue
                    try:
                        if hasattr(p_client, "me") and p_client.me:
                            member = await p_client.get_chat_member(chat_id, p_client.me.id)
                            if member:
                                return tg_call, p_client
                    except Exception:
                        pass
    except Exception as ex:
        LOGS.debug(f"get_best_vc_client note: {ex}")

    # If exclude_client is specified and matches default pytgcalls_client, pick another client from pool
    if exclude_client is not None:
        for k, cl in pytgcalls_clients.items():
            if cl is not exclude_client and cl != exclude_client:
                return cl, pyro_vc_clients.get(k) or vcClient

    # Fallback to default/main client
    return pytgcalls_client, pyro_vc_client or vcClient


# ──────────────────────────────────────────────────────────────────────────────
# StreamEnded handler
# ──────────────────────────────────────────────────────────────────────────────

def _register_stream_handler(client_instance=None) -> None:
    target_client = client_instance or pytgcalls_client
    if target_client is None or StreamEnded is None:
        return

    try:
        @target_client.on_update()
        async def _on_stream_ended(*args, **kwargs):
            if len(args) == 2:
                _, update = args
            elif len(args) == 1:
                update = args[0]
            else:
                update = kwargs.get("update")

            if not isinstance(update, StreamEnded):
                return

            chat_id = getattr(update, "chat_id", None)
            if not chat_id:
                return

            source = VC_STREAM_FILES.get(chat_id, "")
            start_t = VC_STREAM_START_TIME.get(chat_id, 0)
            elapsed = time() - start_t

            # Ignore silence audio finish events or premature end events (within 5 seconds of stream start)
            if not source or "silence" in str(source).lower() or "soundhelix" in str(source).lower() or elapsed < 5.0:
                return

            callback = VC_PLAYOUT_CALLBACKS.get(chat_id)
            if callback:
                try:
                    await callback(None, source, None)
                except Exception as _cb_err:
                    LOGS.exception(f"Playout callback error (chat {chat_id}): {_cb_err}")
    except Exception as er:
        LOGS.debug(f"_register_stream_handler error: {er}")

_register_stream_handler()
for _cl in pytgcalls_clients.values():
    _register_stream_handler(_cl)


# ──────────────────────────────────────────────────────────────────────────────
# GroupCallWrapper  —  thin v3 wrapper exposing the legacy GroupCall interface
# ──────────────────────────────────────────────────────────────────────────────

class GroupCallWrapper:
    """
    Wraps the global PyTgCalls v3 client and presents the legacy
    GroupCall API that play.py, controls.py, vctools.py etc. rely on.
    """

    def __init__(self, chat_id: int, custom_tg_call=None) -> None:
        self._chat_id = chat_id
        self._custom_tg_call = custom_tg_call

    # ── State ──────────────────────────────────────────────────────────────

    @property
    def is_connected(self) -> bool:
        return self._chat_id in ACTIVE_CALLS

    # ── Callback registration ──────────────────────────────────────────────

    def on_network_status_changed(self, callback) -> None:
        """No-op — connectivity is tracked via ACTIVE_CALLS."""
        pass

    async def get_tg_call(self):
        if self._custom_tg_call is not None:
            return self._custom_tg_call
        try:
            tg_call, _ = await get_best_vc_client(self._chat_id)
            if tg_call:
                return tg_call
        except Exception:
            pass
        return pytgcalls_client

    def on_playout_ended(self, callback) -> None:
        VC_PLAYOUT_CALLBACKS[self._chat_id] = callback

    # ── Stream builders ────────────────────────────────────────────────────

    def _audio_stream(self, path: str, extra_ffmpeg_params: str = None) -> "MediaStream":
        base_ff = (
            "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 "
            "-ss 0 -probesize 10000000 -analyzeduration 10000000"
            if path.startswith("http") else ""
        )
        if extra_ffmpeg_params:
            clean_extra = extra_ffmpeg_params.strip()
            if "-af" in clean_extra and "-a:mid" not in clean_extra:
                clean_extra = f"-a:mid {clean_extra}"
            ff_params = f"{base_ff} {clean_extra}".strip()
        else:
            ff_params = base_ff or None

        return MediaStream(
            path,
            audio_path=path,
            audio_parameters=AudioQuality.HIGH,
            video_flags=MediaStream.Flags.IGNORE,
            ffmpeg_parameters=ff_params,
        )

    def _video_stream(self, path: str, with_audio: bool = True) -> "MediaStream":
        ff_params = (
            "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 "
            "-ss 0 -probesize 10000000 -analyzeduration 10000000"
        )
        return MediaStream(
            path,
            audio_parameters=AudioQuality.HIGH,
            video_parameters=VideoQuality.HD_720p,
            audio_flags=(
                MediaStream.Flags.AUTO_DETECT if with_audio
                else MediaStream.Flags.IGNORE
            ),
            ffmpeg_parameters=ff_params if path.startswith("http") else None,
        )

    # ── Call control ────────────────────────────────────────────────────────

    async def join(self, chat_id: int, with_video: bool = False) -> None:
        """Join (or create) a voice chat using 1s silent audio."""
        tg_call = await self.get_tg_call()
        if tg_call is None:
            raise RuntimeError("PyTgCalls client not initialised.")
        silence = _ensure_silence_file()
        VC_STREAM_FILES[chat_id] = silence
        VC_STREAM_START_TIME[chat_id] = time()
        try:
            if with_video:
                stream = MediaStream(
                    silence,
                    audio_parameters=AudioQuality.HIGH,
                    video_parameters=VideoQuality.HD_720p,
                    video_flags=MediaStream.AUTO_DETECT,
                )
            else:
                stream = MediaStream(
                    silence,
                    video_flags=MediaStream.IGNORE,
                )
            await tg_call.play(chat_id, stream)
        except Exception as e:
            LOGS.warning(f"GroupCallWrapper.join({chat_id}) error: {e}")
            raise
        if chat_id not in ACTIVE_CALLS:
            ACTIVE_CALLS.append(chat_id)

    async def start_audio(self, path: str, extra_ffmpeg_params: str = None) -> None:
        """Start (or switch to) streaming audio from *path* (file or URL)."""
        tg_call = await self.get_tg_call()
        if tg_call is None:
            raise RuntimeError("PyTgCalls client not initialised.")
        VC_STREAM_FILES[self._chat_id] = path
        VC_STREAM_START_TIME[self._chat_id] = time()
        stream = self._audio_stream(path, extra_ffmpeg_params=extra_ffmpeg_params)
        try:
            await tg_call.play(self._chat_id, stream)
            if self._chat_id not in ACTIVE_CALLS:
                ACTIVE_CALLS.append(self._chat_id)
        except Exception as e:
            LOGS.exception(f"start_audio({self._chat_id}): {e}")
            raise

    async def start_video(self, path: str, with_audio: bool = True) -> None:
        """Start (or switch to) streaming video from *path*."""
        tg_call = await self.get_tg_call()
        if tg_call is None:
            raise RuntimeError("PyTgCalls client not initialised.")
        VC_STREAM_FILES[self._chat_id] = path
        VC_STREAM_START_TIME[self._chat_id] = time()
        stream = self._video_stream(path, with_audio=with_audio)
        try:
            await tg_call.play(self._chat_id, stream)
            if self._chat_id not in ACTIVE_CALLS:
                ACTIVE_CALLS.append(self._chat_id)
        except Exception as e:
            LOGS.exception(f"start_video({self._chat_id}): {e}")
            raise

    async def stop(self) -> None:
        """Leave voice chat and clean up all state for this chat."""
        tg_call = await self.get_tg_call()
        if tg_call is not None:
            with suppress(Exception):
                await tg_call.leave_call(self._chat_id)
        if self._chat_id in ACTIVE_CALLS:
            ACTIVE_CALLS.remove(self._chat_id)
        VC_PLAYOUT_CALLBACKS.pop(self._chat_id, None)
        VC_STREAM_FILES.pop(self._chat_id, None)
        VC_STREAM_START_TIME.pop(self._chat_id, None)

    async def stop_video(self) -> None:
        """Stop the video portion; audio continues."""
        VIDEO_ON.pop(self._chat_id, None)

    async def set_my_volume(self, volume: int) -> None:
        tg_call = await self.get_tg_call()
        if tg_call is None:
            return
        volume = max(1, min(200, volume))
        with suppress(Exception):
            await tg_call.change_volume_call(self._chat_id, volume)

    async def set_is_mute(self, muted: bool) -> None:
        tg_call = await self.get_tg_call()
        if tg_call is None:
            return
        with suppress(Exception):
            if muted:
                await tg_call.mute(self._chat_id)
            else:
                await tg_call.unmute(self._chat_id)

    async def set_pause(self, paused: bool) -> None:
        tg_call = await self.get_tg_call()
        if tg_call is None:
            return
        with suppress(Exception):
            if paused:
                await tg_call.pause(self._chat_id)
            else:
                await tg_call.resume(self._chat_id)

    async def reconnect(self) -> None:
        """Re-join the voice chat (used by .rejoin)."""
        tg_call = await self.get_tg_call()
        if tg_call is None:
            raise NotInCallError("PyTgCalls client not initialised.")
        with suppress(Exception):
            await tg_call.leave_call(self._chat_id)
        if self._chat_id in ACTIVE_CALLS:
            ACTIVE_CALLS.remove(self._chat_id)
        path = VC_STREAM_FILES.get(self._chat_id)
        if path:
            await self.start_audio(path)
        else:
            await self.join(self._chat_id)

    def restart_playout(self) -> None:
        """Re-play the current song from the beginning."""
        path = VC_STREAM_FILES.get(self._chat_id)
        if path and pytgcalls_client:
            asyncio.create_task(self.start_audio(path))


# ──────────────────────────────────────────────────────────────────────────────
# VC_AUTHS
# ──────────────────────────────────────────────────────────────────────────────

def VC_AUTHS() -> list:
    _vcsudos = udB.get_key("VC_SUDOS") or []
    return [int(a) for a in [*owner_and_sudos(), *_vcsudos]]


# ──────────────────────────────────────────────────────────────────────────────
# Player
# ──────────────────────────────────────────────────────────────────────────────

class Player:
    def __init__(self, chat: int, event=None, video: bool = False, custom_tg_call=None) -> None:
        self._chat         = chat
        self._current_chat = event.chat_id if event else LOG_CHANNEL
        self._video        = video
        if CLIENTS.get(chat) and custom_tg_call is None:
            self.group_call = CLIENTS[chat]
        else:
            self.group_call = GroupCallWrapper(chat, custom_tg_call=custom_tg_call)
            CLIENTS[chat]   = self.group_call

    async def make_vc_active(self):
        """Create a voice chat in the group (owner permission required)."""
        try:
            await vcClient(
                functions.phone.CreateGroupCallRequest(
                    self._chat, title="🎧 Champu Music 🎶"
                )
            )
        except Exception as e:
            LOGS.exception(e)
            return False, e
        return True, None

    async def startCall(self):
        # Stop any existing video streams first
        if VIDEO_ON:
            for cid in list(VIDEO_ON):
                with suppress(Exception):
                    await VIDEO_ON[cid].stop()
            VIDEO_ON.clear()
            await asyncio.sleep(1)

        if self._video:
            # Video mode: leave all other chats
            for cid in list(CLIENTS):
                if cid != self._chat:
                    with suppress(Exception):
                        await CLIENTS[cid].stop()
                    CLIENTS.pop(cid, None)
            VIDEO_ON[self._chat] = self.group_call

        if self._chat not in ACTIVE_CALLS:
            self.group_call.on_network_status_changed(self.on_network_changed)
            self.group_call.on_playout_ended(self.playout_ended_handler)
            try:
                await self.group_call.join(self._chat)
            except GroupCallNotFoundError as er:
                LOGS.info(f"No active group call, creating one: {er}")
                ok, err = await self.make_vc_active()
                if err:
                    return False, err
                await asyncio.sleep(2)
                try:
                    await self.group_call.join(self._chat)
                except Exception as e:
                    LOGS.exception(e)
                    return False, e
            except Exception as e:
                LOGS.exception(e)
                return False, e
        return True, None

    async def on_network_changed(self, call, is_connected: bool) -> None:
        chat = self._chat
        if is_connected:
            if chat not in ACTIVE_CALLS:
                ACTIVE_CALLS.append(chat)
        elif chat in ACTIVE_CALLS:
            ACTIVE_CALLS.remove(chat)

    async def playout_ended_handler(self, call, source, mtype) -> None:
        """Called by StreamEnded event — delete downloaded file, advance queue."""
        if source:
            with suppress(Exception):
                if os.path.exists(source):
                    os.remove(source)
        await self.play_from_queue()

    async def play_from_queue(self) -> None:
        chat_id = int(self._chat)
        # Stop video mode if active
        if chat_id in VIDEO_ON:
            with suppress(Exception):
                await self.group_call.stop_video()
            VIDEO_ON.pop(chat_id, None)

        played_successfully = False
        while VC_QUEUE.get(chat_id):
            try:
                pos = list(VC_QUEUE[chat_id].keys())[0]
                info = VC_QUEUE[chat_id][pos]
            except (IndexError, KeyError):
                break

            song = info.get("song")
            link = info.get("link", "")
            title = info.get("title", "Unknown")
            thumb = info.get("thumb")
            from_user = info.get("from_user", "User")
            dur = info.get("duration", "♾")

            if not song and link:
                try:
                    song = await get_stream_link(link)
                except Exception as ex:
                    LOGS.error(f"Stream resolution error for pos #{pos} ({title}): {ex}")
                    # Pop broken song from queue to avoid deadlock loop
                    with suppress(Exception):
                        VC_QUEUE[chat_id].pop(pos)
                        if not VC_QUEUE[chat_id]:
                            VC_QUEUE.pop(chat_id, None)
                    with suppress(Exception):
                        await vcClient.send_message(
                            self._current_chat,
                            f"⚠️ <strong>Stream Error:</strong> Could not extract stream link for <a href={link}>{title}</a>.\n<i>Skipping to next song...</i>",
                            parse_mode="html",
                        )
                    continue

            if not song:
                # Remove unplayable item
                with suppress(Exception):
                    VC_QUEUE[chat_id].pop(pos)
                    if not VC_QUEUE[chat_id]:
                        VC_QUEUE.pop(chat_id, None)
                continue

            # Start the song
            try:
                await self.group_call.start_audio(song)
            except ParticipantJoinMissingError:
                if await self.vc_joiner():
                    with suppress(Exception):
                        await self.group_call.start_audio(song)
            except Exception as er:
                LOGS.exception(f"Audio start error for #{pos}: {er}")
                with suppress(Exception):
                    VC_QUEUE[chat_id].pop(pos)
                    if not VC_QUEUE[chat_id]:
                        VC_QUEUE.pop(chat_id, None)
                with suppress(Exception):
                    await vcClient.send_message(
                        self._current_chat,
                        f"⚠️ <strong>Playback Error:</strong> Failed to play <a href={link}>{title}</a>.\n<i>Skipping...</i>",
                        parse_mode="html",
                    )
                continue

            # Delete previous "now playing" message
            if chat_id in MSGID_CACHE:
                with suppress(Exception):
                    await MSGID_CACHE[chat_id].delete()
                del MSGID_CACHE[chat_id]

            # Send new "now playing" message
            text = (
                f"<blockquote><b>🎵 NOW PLAYING #{pos} IN VC 🎵</b></blockquote>\n\n"
                f"<b>🎧 Song Name:</b> <a href=\"{link}\"><b>{title}</b></a>\n"
                f"<b>⏱️ Duration:</b> <code>{dur}</code>\n"
                f"<b>👤 Requested By:</b> {from_user}\n\n"
                "✨ <b>Powered by @TheChampu</b>"
            )
            try:
                msg = await vcClient.send_message(
                    self._current_chat,
                    text,
                    file=thumb,
                    link_preview=False,
                    parse_mode="html",
                )
            except Exception:
                try:
                    msg = await vcClient.send_message(
                        self._current_chat,
                        text,
                        link_preview=False,
                        parse_mode="html",
                    )
                except Exception:
                    msg = None

            if msg:
                MSGID_CACHE[chat_id] = msg

            # Remove played item from queue
            with suppress(Exception):
                VC_QUEUE[chat_id].pop(pos)
                if not VC_QUEUE[chat_id]:
                    VC_QUEUE.pop(chat_id, None)

            played_successfully = True
            break

        if not played_successfully and not VC_QUEUE.get(chat_id):
            # Queue exhausted — leave the voice chat cleanly
            with suppress(Exception):
                await self.group_call.stop()
            CLIENTS.pop(chat_id, None)
            with suppress(Exception):
                await vcClient.send_message(
                    self._current_chat,
                    f"🎵 Queue finished. Left VC: <code>{chat_id}</code>",
                    parse_mode="html",
                )

    async def vc_joiner(self) -> bool:
        chat_id = self._chat
        done, err = await self.startCall()
        if done:
            with suppress(Exception):
                await vcClient.send_message(
                    self._current_chat,
                    f"• Joined VC in <code>{chat_id}</code>",
                    parse_mode="html",
                )
            return True

        # If VC account is not in the group, auto-invite it using the main userbot client
        if vcClient and hasattr(vcClient, "me") and vcClient.me:
            try:
                from pyChampu import Champu_bot
                await Champu_bot(
                    functions.channels.InviteToChannelRequest(
                        channel=chat_id,
                        users=[vcClient.me.id],
                    )
                )
                await asyncio.sleep(1)
                done, err = await self.startCall()
                if done:
                    return True
            except Exception as inv_err:
                LOGS.debug(f"Auto-invite VC account note: {inv_err}")

        with suppress(Exception):
            await vcClient.send_message(
                self._current_chat,
                f"<strong>ERROR joining VC</strong> <code>{chat_id}</code>:\n<code>{err}</code>",
                parse_mode="html",
            )
        return False


# ──────────────────────────────────────────────────────────────────────────────
# vc_asst  —  decorator for vcbot command handlers
# ──────────────────────────────────────────────────────────────────────────────

def vc_asst(dec, **kwargs):
    def ult(func):
        kwargs["func"] = (
            lambda e: not e.is_private and not e.via_bot_id and not e.fwd_from
        )
        vc_hndlr = udB.get_key("VC_HNDLR")
        handler_list = list(dict.fromkeys([h for h in [vc_hndlr, HNDLR, SUDO_HNDLR] if h]))
        kwargs["pattern"] = compile_pattern(dec, handler_list)
        vc_auth = kwargs.pop("vc_auth", True)

        async def vc_handler(e):
            if not e.out:
                text = getattr(e, "text", "") or ""
                valid_sudo_prefixes = [p for p in [SUDO_HNDLR, vc_hndlr] if p]
                if HNDLR and HNDLR not in valid_sudo_prefixes:
                    if text.startswith(HNDLR) and not any(text.startswith(p) for p in valid_sudo_prefixes):
                        return
            key    = udB.get_key("VC_AUTH_GROUPS") or {}
            VCAUTH = list(key.keys())
            if not (
                e.out
                or (e.sender_id in VC_AUTHS())
                or (vc_auth and e.chat_id in VCAUTH)
            ):
                return
            if vc_auth and key.get(e.chat_id):
                if key[e.chat_id].get("admins") and not (await admin_check(e)):
                    return
            try:
                await func(e)
            except Exception as _vc_err:
                LOGS.exception(_vc_err)
                with suppress(Exception):
                    await asst.send_message(
                        LOG_CHANNEL,
                        f"VC Error — <code>{UltVer}</code>\n\n"
                        f"<code>{e.text}</code>\n\n"
                        f"<code>{format_exc()}</code>",
                        parse_mode="html",
                    )

        vcClient.add_event_handler(vc_handler, events.NewMessage(**kwargs))

    return ult


# ──────────────────────────────────────────────────────────────────────────────
# Queue helpers
# ──────────────────────────────────────────────────────────────────────────────

def add_to_queue(
    chat_id: int,
    song,
    song_name: str,
    link: str,
    thumb,
    from_user: str,
    duration: str,
) -> dict:
    try:
        play_at = sorted(VC_QUEUE[chat_id].keys())[-1] + 1
    except (KeyError, IndexError):
        play_at = 1
    entry = {
        play_at: {
            "song":      song,
            "title":     song_name,
            "link":      link,
            "thumb":     thumb,
            "from_user": from_user,
            "duration":  duration,
        }
    }
    if VC_QUEUE.get(chat_id):
        VC_QUEUE[int(chat_id)].update(entry)
    else:
        VC_QUEUE[chat_id] = entry
    return VC_QUEUE[chat_id]


def list_queue(chat: int) -> str:
    if not VC_QUEUE.get(chat):
        return ""
    lines = []
    for n, x in enumerate(list(VC_QUEUE[chat].keys())[:18], start=1):
        d = VC_QUEUE[chat][x]
        lines.append(
            f'<strong>{n}. <a href={d["link"]}>{d["title"]}</a>:</strong> '
            f'<i>By: {d["from_user"]}</i>'
        )
    return "\n".join(lines) + "\n\n....."


async def get_from_queue(chat_id: int):
    pos  = list(VC_QUEUE[int(chat_id)].keys())[0]
    info = VC_QUEUE[int(chat_id)][pos]
    song = info.get("song")
    if not song:
        song = await get_stream_link(info["link"])
    return (
        song,
        info["title"],
        info["link"],
        info["thumb"],
        info["from_user"],
        pos,
        info["duration"],
    )


# ──────────────────────────────────────────────────────────────────────────────
# Download / stream helpers
# ──────────────────────────────────────────────────────────────────────────────

_VC_COOKIE_COOLDOWN_UNTIL: dict = {}
_VC_COOKIE_COOLDOWN_SECONDS = 1800.0
_LAST_VC_COOKIE_FILE: str = ""


def _all_cookie_files() -> list:
    try:
        from assistant.cookies_manager import restore_cookies_from_db
        restore_cookies_from_db()
    except Exception:
        pass
    out = []
    cookies_dir = os.path.join(os.getcwd(), "resources", "cookies")
    if os.path.isdir(cookies_dir):
        for f in sorted(os.listdir(cookies_dir)):
            p = os.path.join(cookies_dir, f)
            if os.path.isfile(p) and (f.endswith(".txt") or f.endswith(".json")) and os.path.getsize(p) > 0:
                out.append(p)
    for name in ("cookies.txt", "youtube.cookies", "youtube_cookies.txt"):
        p = os.path.join(os.getcwd(), name)
        if os.path.isfile(p) and os.path.getsize(p) > 0 and p not in out:
            out.append(p)
    now = time()
    fresh = [p for p in out if now >= _VC_COOKIE_COOLDOWN_UNTIL.get(p, 0.0)]
    ordered = fresh if fresh else out
    if _LAST_VC_COOKIE_FILE and _LAST_VC_COOKIE_FILE in ordered:
        ordered.remove(_LAST_VC_COOKIE_FILE)
        ordered.insert(0, _LAST_VC_COOKIE_FILE)
    return ordered


def _get_cookie_file() -> str:
    files = _all_cookie_files()
    return files[0] if files else ""


async def get_stream_link(ytlink: str, video: bool = False) -> str:
    """Return direct playable stream URL via Shruti API, YoutubeDL Python API, or yt-dlp CLI (with multi-client & multi-cookie fallback)."""
    global _LAST_VC_COOKIE_FILE
    if os.path.exists(ytlink):
        return ytlink

    cookie_files = _all_cookie_files()

    # 1. Try Shruti API (ordered custom URL -> live default https://api.shrutibots.in)
    api_candidates = []
    raw_url = (
        os.environ.get("SHRUTI_API_URL")
        or os.environ.get("YT_API_URL")
        or udB.get_key("SHRUTI_API_URL")
        or udB.get_key("YT_API_URL")
        or API_URL
    ).strip().rstrip("/")
    raw_key = (
        os.environ.get("SHRUTI_API_KEY")
        or os.environ.get("YT_API_KEY")
        or udB.get_key("SHRUTI_API_KEY")
        or udB.get_key("YT_API_KEY")
        or API_KEY
    ).strip()
    live_default = ("https://api.shrutibots.in", "ShrutiBotsCCUtPklIdSHkFf6oRpDU")
    if raw_url and "api01.shrutibots.site" not in raw_url.lower():
        eff_key = live_default[1] if (raw_url == live_default[0] and raw_key in ("", "ShrutiBotsPSfFcjvTLgzCNPn4k3mq")) else raw_key
        api_candidates.append((raw_url, eff_key))
    if live_default not in api_candidates:
        api_candidates.append(live_default)

    api_target = ytlink
    m_yt = re.search(
        r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/|embed/)|youtu\.be/)([A-Za-z0-9_-]{6,15})",
        ytlink,
    )
    if m_yt:
        api_target = f"https://www.youtube.com/watch?v={m_yt.group(1)}"

    for cand_url, cand_key in api_candidates:
        if time() < _VC_API_COOLDOWN_UNTIL.get(cand_url, 0.0):
            continue
        try:
            api_type = "video" if video else "audio"
            api_stream_url = f"{cand_url}/download?url={quote(api_target)}&type={api_type}&api_key={cand_key}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Range": "bytes=0-100",
                "x-api-key": cand_key,
                "Authorization": f"Bearer {cand_key}",
            }
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
                resp = await client.get(api_stream_url, headers=headers)
                ctype = (resp.headers.get("content-type") or "").lower()
                if resp.status_code in (200, 206) and not any(t in ctype for t in ("application/json", "text/html", "text/plain")):
                    return api_stream_url
        except Exception as api_err:
            err_low = str(api_err).lower()
            is_conn_err = any(
                k in err_low
                for k in (
                    "name or service not known",
                    "getaddrinfo failed",
                    "nodename",
                    "connection refused",
                    "cannot connect",
                    "connecterror",
                    "connecttimeout",
                )
            )
            if is_conn_err:
                _VC_API_COOLDOWN_UNTIL[cand_url] = time() + _VC_API_COOLDOWN_SECONDS
                LOGS.info(f"VC API host {cand_url} unreachable; skipping for {_VC_API_COOLDOWN_SECONDS}s ({api_err})")
            else:
                LOGS.warning(f"Shruti API stream fetch note: {api_err}")

    def _pick_url_from_info(info):
        if not info:
            return None
        if info.get("url"):
            return info["url"]
        formats = info.get("formats", [])
        if video:
            muxed = [f for f in formats if f.get("acodec") != "none" and f.get("vcodec") != "none" and f.get("url")]
            if muxed:
                return muxed[-1]["url"]
        else:
            audio_formats = [f for f in formats if f.get("acodec") != "none" and f.get("url")]
            if audio_formats:
                return audio_formats[-1]["url"]
        with_url = [f for f in formats if f.get("url")]
        if with_url:
            return with_url[-1]["url"]
        return None

    # 2. Try YoutubeDL Python API with cookie rotation & multi-client bot bypass
    if YoutubeDL is not None:
        loop = asyncio.get_event_loop()
        attempts = [(cf, ["web", "mweb", "tv_embedded"]) for cf in cookie_files] + [
            (None, ["tv_embedded", "ios"]),
            (None, ["android_vr", "mweb"]),
            (None, ["web"]),
        ]
        last_ex = None
        for cf, clients in attempts:
            def _extract(cfile=cf, client_list=clients):
                ydl_opts = {
                    "format": "bestvideo+bestaudio/best" if video else "bestaudio/best",
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "nocheckcertificate": True,
                    "geo_bypass": True,
                    "extractor_args": {"youtube": {"player_client": client_list}},
                }
                if cfile:
                    ydl_opts["cookiefile"] = cfile
                with YoutubeDL(ydl_opts) as ydl:
                    return _pick_url_from_info(ydl.extract_info(ytlink, download=False))

            try:
                stream_url = await loop.run_in_executor(None, _extract)
                if stream_url:
                    if cf:
                        _LAST_VC_COOKIE_FILE = cf
                    return stream_url
            except Exception as ex:
                last_ex = ex
                err_l = str(ex).lower()
                if cf and ("not a bot" in err_l or "cookie" in err_l or "expired" in err_l):
                    _VC_COOKIE_COOLDOWN_UNTIL[cf] = time() + _VC_COOKIE_COOLDOWN_SECONDS
                continue
        if last_ex:
            LOGS.warning(f"YoutubeDL Python extraction failed for {ytlink}: {last_ex}")

    # 3. Fallback to CLI yt-dlp -g across resilient clients
    fmt = "bestvideo+bestaudio/best" if video else "bestaudio/best"
    cookie_file = cookie_files[0] if cookie_files else ""
    cookie_cli = f'--cookies "{cookie_file}"' if cookie_file else ""
    for client_arg, c_flag in (
        ('--extractor-args "youtube:player_client=tv_embedded,ios"', ""),
        ('--extractor-args "youtube:player_client=android_vr,mweb"', ""),
        ('--extractor-args "youtube:player_client=web,mweb"', cookie_cli),
    ):
        if c_flag == "" and client_arg.startswith('--extractor-args "youtube:player_client=web') and not cookie_cli:
            continue
        out, _ = await bash(
            f'yt-dlp -g -f "{fmt}" {c_flag} --no-playlist --no-warnings --no-check-certificates {client_arg} -- "{ytlink}"'
        )
        lines = [l.strip() for l in (out or "").splitlines() if l.strip()]
        if lines:
            return lines[0]

    # 4. Final Fallback: Download audio locally into downloads/
    os.makedirs("downloads", exist_ok=True)
    import hashlib
    file_id = hashlib.md5(ytlink.encode()).hexdigest()[:10]
    out_file = os.path.join("downloads", f"vc_{file_id}.m4a")

    if os.path.exists(out_file) and os.path.getsize(out_file) > 1000:
        return out_file

    dl_cmd = (
        f'yt-dlp -f "bestaudio/best" {cookie_cli} --no-warnings --no-check-certificates '
        f'--extractor-args "youtube:player_client=tv_embedded,android_vr,ios" '
        f'--no-playlist -o "{out_file}" -- "{ytlink}"'
    )
    await bash(dl_cmd)

    if os.path.exists(out_file) and os.path.getsize(out_file) > 1000:
        return out_file

    for f in os.listdir("downloads"):
        if f.startswith(f"vc_{file_id}"):
            filepath = os.path.join("downloads", f)
            if os.path.isfile(filepath) and os.path.getsize(filepath) > 1000:
                return filepath

    raise RuntimeError(f"yt-dlp returned no stream URL and download failed for: {ytlink}")


async def download(query: str):
    """Search YouTube (or use direct URL) and return stream info."""
    if query.startswith("https://") and "youtube" not in query.lower() and "youtu.be" not in query.lower():
        return query, None, query, query, "Unknown"

    link = query
    title = query
    thumb = "https://telegra.ph/file/22bb2349da20c7524e4db.mp4"
    dur = "♾"

    if VideosSearch is not None:
        try:
            loop = asyncio.get_event_loop()
            search = await loop.run_in_executor(None, lambda: VideosSearch(query, limit=1).result())
            if search and search.get("result"):
                data = search["result"][0]
                link = data["link"]
                title = data["title"]
                dur = data.get("duration") or "♾"
                thumb = f"https://i.ytimg.com/vi/{data['id']}/hqdefault.jpg"
        except Exception as ex:
            LOGS.warning(f"VideosSearch note for '{query}': {ex}")

    # Fallback to yt-dlp search if link is still not a valid URL
    if not (link.startswith("http://") or link.startswith("https://")):
        cookie_file = _get_cookie_file()
        cookie_cli = f'--cookies "{cookie_file}"' if cookie_file else ""
        out_meta, _ = await bash(f'yt-dlp -j {cookie_cli} --no-warnings --no-check-certificates "ytsearch1:{query}"')
        if out_meta:
            try:
                import json
                meta = json.loads(out_meta.splitlines()[0])
                title = meta.get("title") or title
                dur = meta.get("duration_string") or dur
                vid_id = meta.get("id")
                if vid_id:
                    thumb = f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg"
                    link = f"https://www.youtube.com/watch?v={vid_id}"
            except Exception as ex:
                LOGS.warning(f"yt-dlp search parse failed: {ex}")

        if not (link.startswith("http://") or link.startswith("https://")):
            try:
                from pyChampu.fns.ytdl import get_yt_link
                fallback_url = await asyncio.to_thread(get_yt_link, query)
                if fallback_url:
                    link = fallback_url
            except Exception as ex:
                LOGS.warning(f"get_yt_link fallback failed: {ex}")

    # Fallback to yt-dlp metadata extraction if title is still URL
    if title == query and ("youtube" in query.lower() or "youtu.be" in query.lower()):
        cookie_file = _get_cookie_file()
        cookie_cli = f'--cookies "{cookie_file}"' if cookie_file else ""
        out_meta, _ = await bash(f'yt-dlp -j {cookie_cli} --no-warnings -- "{query}"')
        if out_meta:
            try:
                import json
                meta = json.loads(out_meta.splitlines()[0])
                title = meta.get("title") or title
                dur = meta.get("duration_string") or dur
                vid_id = meta.get("id")
                if vid_id:
                    thumb = f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg"
                    link = f"https://www.youtube.com/watch?v={vid_id}"
            except Exception:
                pass

    dl = await get_stream_link(link, video=False)
    return dl, thumb, title, link, dur


async def vid_download(query: str):
    """Search YouTube for a video and return stream info."""
    link = query
    title = query
    thumb = "https://telegra.ph/file/22bb2349da20c7524e4db.mp4"
    dur = "♾"

    if VideosSearch is not None:
        try:
            loop = asyncio.get_event_loop()
            search = await loop.run_in_executor(None, lambda: VideosSearch(query, limit=1).result())
            if search and search.get("result"):
                data = search["result"][0]
                link = data["link"]
                title = data["title"]
                dur = data.get("duration") or "♾"
                thumb = f"https://i.ytimg.com/vi/{data['id']}/hqdefault.jpg"
        except Exception as ex:
            LOGS.warning(f"VideosSearch video note for '{query}': {ex}")

    # Fallback to yt-dlp search if link is still not a valid URL
    if not (link.startswith("http://") or link.startswith("https://")):
        cookie_file = _get_cookie_file()
        cookie_cli = f'--cookies "{cookie_file}"' if cookie_file else ""
        out_meta, _ = await bash(f'yt-dlp -j {cookie_cli} --no-warnings --no-check-certificates "ytsearch1:{query}"')
        if out_meta:
            try:
                import json
                meta = json.loads(out_meta.splitlines()[0])
                title = meta.get("title") or title
                dur = meta.get("duration_string") or dur
                vid_id = meta.get("id")
                if vid_id:
                    thumb = f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg"
                    link = f"https://www.youtube.com/watch?v={vid_id}"
            except Exception as ex:
                LOGS.warning(f"yt-dlp video search parse failed: {ex}")

        if not (link.startswith("http://") or link.startswith("https://")):
            try:
                from pyChampu.fns.ytdl import get_yt_link
                fallback_url = await asyncio.to_thread(get_yt_link, query)
                if fallback_url:
                    link = fallback_url
            except Exception as ex:
                LOGS.warning(f"get_yt_link fallback failed: {ex}")

    video = await get_stream_link(link, video=True)
    return video, thumb, title, link, dur


async def dl_playlist(chat: int, from_user: str, link: str):
    """Enqueue all videos from a YouTube playlist; return first item info."""
    links = await get_videos_link(link)
    if not links:
        raise ValueError("No links found in playlist.")

    if VideosSearch is None:
        raise ImportError("'youtube-search-python' not installed.")

    # First item — returned to caller for immediate play
    loop = asyncio.get_event_loop()
    try:
        search = await loop.run_in_executor(None, lambda: VideosSearch(links[0], limit=1).result())
        vid1   = search["result"][0]
        song   = await get_stream_link(vid1["link"])
        thumb  = f"https://i.ytimg.com/vi/{vid1['id']}/hqdefault.jpg"
        dur    = vid1.get("duration") or "♾"
        title  = vid1["title"]
        vlink  = vid1["link"]
    except Exception:
        song   = await get_stream_link(links[0])
        thumb  = "https://telegra.ph/file/22bb2349da20c7524e4db.mp4"
        dur    = "♾"
        title  = "YouTube Playlist Video"
        vlink  = links[0]

    # Remaining items — enqueue in background
    async def _enqueue_rest():
        for z in links[1:]:
            try:
                s = await loop.run_in_executor(None, lambda: VideosSearch(z, limit=1).result())
                v = s["result"][0]
                t = v["title"]
                l = v["link"]
                th = f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg"
                d = v.get("duration") or "♾"
            except Exception:
                t = "YouTube Playlist Video"
                l = z
                th = "https://telegra.ph/file/22bb2349da20c7524e4db.mp4"
                d = "♾"
            add_to_queue(chat, None, t, l, th, from_user, d)
    asyncio.create_task(_enqueue_rest())

    return song, thumb, title, vlink, dur


async def file_download(event, reply, fast_download: bool = True):
    """Download a media file from a replied message and return info."""
    thumb = "https://telegra.ph/file/22bb2349da20c7524e4db.mp4"
    title = (
        getattr(reply.file, "title", None)
        or getattr(reply.file, "name", None)
        or f"{str(time())}.mp4"
    )
    fname = getattr(reply.file, "name", None) or f"{str(time())}.mp4"

    if fast_download:
        dl_obj = await downloader(
            f"vcbot/downloads/{fname}",
            reply.media.document,
            event,
            time(),
            f"Downloading {title}...",
        )
        dl = dl_obj.name
    else:
        dl = await reply.download_media()

    dur = (
        time_formatter(reply.file.duration * 1000)
        if getattr(reply.file, "duration", None)
        else "🤷‍♂️"
    )

    # Thumbnail
    doc = getattr(reply, "document", None)
    if doc and getattr(doc, "thumbs", None):
        with suppress(Exception):
            thumb = await reply.download_media("vcbot/downloads/", thumb=-1)

    link = getattr(reply, "message_link", None) or ""
    return dl, thumb, title, link, dur


# ──────────────────────────────────────────────────────────────────────────────
