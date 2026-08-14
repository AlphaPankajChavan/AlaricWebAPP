"""
Filename: audio_control.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: thread to control audio playback
"""

import sys
import re
import subprocess
import time
import wave
from threading import Thread
import pyaudio  # pylint: disable=import-error
from . import global_var

AUDIO_OPENING = "/home/linaro/audio/open.wav"
AUDIO_CLOSING = "/home/linaro/audio/close.wav"
AUDIO_POWER_ON = "/home/linaro/audio/powered_on.wav"
AUDIO_POWER_OFF = "/home/linaro/audio/powered_off.wav"
AUDIO_CAUTION = "/home/linaro/audio/caution.wav"
AUDIO_CONFIGURATION_MODE = "/home/linaro/audio/configuration.wav"
AUDIO_ACTIVITY_COMPLETE = "/home/linaro/audio/activity_complete.wav"
AUDIO_SILENCE_TAIL_SEC = 0.15

BLE_DUCK_VOLUME_PERCENT = 25
DUCK_FADE_STEP = 5
DUCK_FADE_INTERVAL = 0.05
RESTORE_DELAY = 0.2
BM64_DUCK_STEPS = 4
ENABLE_BM64_UART_DUCKING = 1

_ducked_volume_state = None

VOLUME_BACKENDS = (
    ("bluealsa", ("amixer", "-D", "bluealsa", "sget", "A2DP")),
    ("bluealsa", ("amixer", "-D", "bluealsa", "sget", "PCM")),
    ("bluealsa", ("amixer", "-D", "bluealsa", "sget", "Music")),
)

audio_map = {
    "OPENING": (AUDIO_OPENING, True),
    "CLOSING": (AUDIO_CLOSING, True),
    "POWER_ON": (AUDIO_POWER_ON, True),
    "POWER_OFF": (AUDIO_POWER_OFF, False),
    "CAUTION": (AUDIO_CAUTION, True),
    "CONFIG_MODE_ENTRY": (AUDIO_CONFIGURATION_MODE, True),
    "ACTIVITY_COMPLETE": (AUDIO_ACTIVITY_COMPLETE, True),
}


def _run_volume_cmd(cmd, logger=None):
    """
    Run a mixer command and return completed process.
    """
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False
        )
        if logger:
            logger.debug(
                "audio volume cmd=%s rc=%s out=%s err=%s",
                list(cmd),
                proc.returncode,
                proc.stdout.strip(),
                proc.stderr.strip()
            )
        return proc
    except Exception as error:
        if logger:
            logger.debug("audio volume cmd failed %s: %s", list(cmd), error)
        return None


def _parse_volume_percent(output):
    """
    Parse the first mixer volume percentage from command output.
    """
    matches = re.findall(r"(\d{1,3})%", output or "")
    if not matches:
        return None
    return max(0, min(100, int(matches[0])))


def _parse_bluez_volume(output):
    """
    Parse BlueZ MediaTransport1 Volume from busctl output.
    """
    match = re.search(r"\b[quyt]\s+(\d+)", output or "")
    if not match:
        return None
    raw_volume = max(0, min(127, int(match.group(1))))
    return int(round(raw_volume * 100 / 127.0))


def _discover_bluez_backends(logger=None):
    """
    Discover BlueZ MediaTransport1 paths that expose absolute volume.
    """
    proc = _run_volume_cmd(("busctl", "tree", "org.bluez"), logger)
    if not proc or proc.returncode != 0:
        return []

    backends = []
    for line in proc.stdout.splitlines():
        match = re.search(r"(/org/bluez/\S+)", line)
        if not match:
            continue
        path = match.group(1).rstrip()
        vol_proc = _run_volume_cmd(
            ("busctl", "get-property", "org.bluez", path,
             "org.bluez.MediaTransport1", "Volume"),
            logger
        )
        if vol_proc and vol_proc.returncode == 0 and _parse_bluez_volume(vol_proc.stdout) is not None:
            backend = ("bluez", path)
            if backend not in backends:
                backends.append(backend)
    return backends


def _discover_bluealsa_backends(logger=None):
    """
    Discover BlueALSA mixer controls for connected BLE/A2DP devices.
    """
    proc = _run_volume_cmd(("amixer", "-D", "bluealsa", "scontrols"), logger)
    if not proc or proc.returncode != 0:
        return []

    backends = []
    for line in proc.stdout.splitlines():
        match = re.search(r"'([^']+)'", line)
        if not match:
            continue
        control_name = match.group(1)
        backend = ("bluealsa", ("amixer", "-D", "bluealsa", "sget", control_name))
        if backend not in backends:
            backends.append(backend)
    return backends


def _set_backend_volume(backend, percent, logger=None):
    """
    Set volume for the backend returned by get_current_audio_volume().
    """
    percent = max(0, min(100, int(percent)))
    backend_type, target = backend
    if backend_type == "bluealsa":
        cmd = target
        set_cmd = list(cmd)
        set_cmd[set_cmd.index("sget")] = "sset"
        set_cmd.append(f"{percent}%")
    elif backend_type == "bluez":
        raw_volume = int(round(percent * 127 / 100.0))
        set_cmd = [
            "busctl", "set-property", "org.bluez", target,
            "org.bluez.MediaTransport1", "Volume", "q", str(raw_volume)
        ]
    elif backend_type == "bm64":
        return _set_bm64_volume_steps(percent, target, logger)
    else:
        return False

    proc = _run_volume_cmd(set_cmd, logger)
    return bool(proc and proc.returncode == 0)


def _set_bm64_volume_steps(percent, target, logger=None):
    """
    Duck/restore BM64 module volume by sending AVRCP-style volume key events.
    """
    try:
        from . import bluetooth_control  # pylint: disable=import-outside-toplevel
    except Exception as error:
        if logger:
            logger.debug("BM64 volume backend unavailable: %s", error)
        return False

    direction, total_steps = target[:2]
    steps = int(total_steps)
    if steps <= 0:
        return True

    if direction == "down":
        volume_func = bluetooth_control.volume_down
    else:
        volume_func = bluetooth_control.volume_up

    success = True
    for step in range(steps):
        success = volume_func(logger) and success
        if logger:
            logger.debug(
                "BM64 volume %s step %s/%s requested target=%s%%",
                direction,
                step + 1,
                steps,
                percent
            )
        time.sleep(DUCK_FADE_INTERVAL)
    return success


def _get_backend_volume(backend, logger=None):
    """
    Read current percentage volume from a specific backend.
    """
    backend_type, target = backend
    if backend_type == "bluez":
        proc = _run_volume_cmd(
            ("busctl", "get-property", "org.bluez", target,
             "org.bluez.MediaTransport1", "Volume"),
            logger
        )
        if proc and proc.returncode == 0:
            return _parse_bluez_volume(proc.stdout)
        return None

    if backend_type == "bluealsa":
        proc = _run_volume_cmd(target, logger)
        if proc and proc.returncode == 0:
            return _parse_volume_percent(proc.stdout)
    if backend_type == "bm64":
        return target[2]
    return None


def get_current_audio_volume(logger=None):
    """
    Return BLE volume and backend info from BlueZ, BlueALSA, or BM64 controls.
    """
    backends = []
    for backend in _discover_bluez_backends(logger):
        if backend not in backends:
            backends.append(backend)
    backends.extend(VOLUME_BACKENDS)
    for backend in _discover_bluealsa_backends(logger):
        if backend not in backends:
            backends.append(backend)

    for backend in backends:
        percent = _get_backend_volume(backend, logger)
        if percent is None:
            continue
        if logger:
            logger.debug("current volume before ducking: %s%% via %s", percent, backend)
        return percent, backend

    if ENABLE_BM64_UART_DUCKING:
        try:
            from . import bluetooth_control  # pylint: disable=import-outside-toplevel
            if bluetooth_control.DEVICE_CONNECTED and bluetooth_control.SERIAL_CONNECTION:
                backend = ("bm64", ("down", BM64_DUCK_STEPS, 100))
                if logger:
                    logger.debug(
                        "BLE software mixer absent; using BM64 UART volume ducking steps=%s",
                        BM64_DUCK_STEPS
                    )
                return 100, backend
        except Exception as error:
            if logger:
                logger.debug("BM64 volume backend check failed: %s", error)
    elif logger:
        logger.warning(
            "BM64 UART ducking disabled because it can affect SBC notification output"
        )

    if logger:
        logger.warning(
            "Unable to read BLE-specific BlueZ/BlueALSA/BM64 volume; "
            "notification will play without ducking"
        )
    return None, None


def set_audio_volume(percent, backend=None, logger=None):
    """
    Set BLE volume using selected BlueZ/BlueALSA backend, or auto-detect one if absent.
    """
    if backend is None:
        _, backend = get_current_audio_volume(logger)
    if backend is None:
        return False
    return _set_backend_volume(backend, percent, logger)


def _fade_audio_volume(start_percent, end_percent, backend, logger=None):
    """
    Smoothly fade volume between two levels.
    """
    if backend[0] == "bm64":
        return set_audio_volume(end_percent, backend, logger)

    start_percent = int(start_percent)
    end_percent = int(end_percent)
    if start_percent == end_percent:
        return set_audio_volume(end_percent, backend, logger)

    step = DUCK_FADE_STEP if end_percent > start_percent else -DUCK_FADE_STEP
    volume = start_percent
    success = True
    while (step > 0 and volume < end_percent) or (step < 0 and volume > end_percent):
        volume += step
        if step > 0:
            volume = min(volume, end_percent)
        else:
            volume = max(volume, end_percent)
        success = set_audio_volume(volume, backend, logger) and success
        time.sleep(DUCK_FADE_INTERVAL)
    return success


def duck_ble_audio(logger=None):
    """
    Save current BLE/audio volume and fade down before SBC notification playback.
    """
    global _ducked_volume_state
    if _ducked_volume_state is not None:
        if logger:
            logger.debug("BLE/audio already ducked; preserving saved volume state")
        return True

    current_volume, backend = get_current_audio_volume(logger)
    if current_volume is None or backend is None:
        if logger:
            logger.warning(
                "BLE ducking skipped; keeping SBC notification at full output priority"
            )
        return False

    duck_volume = min(current_volume, BLE_DUCK_VOLUME_PERCENT)
    if backend[0] == "bm64":
        backend = ("bm64", ("down", BM64_DUCK_STEPS, current_volume))
    _ducked_volume_state = (current_volume, backend)
    if logger:
        logger.debug("ducking BLE/audio volume from %s%% to %s%%", current_volume, duck_volume)
    if not _fade_audio_volume(current_volume, duck_volume, backend, logger):
        _ducked_volume_state = None
        if logger:
            logger.warning("BLE ducking command failed for backend: %s", backend)
        return False
    if logger:
        logger.debug("ducked volume: %s%%", duck_volume)
    time.sleep(0.15)
    return True


def restore_ble_audio(logger=None):
    """
    Restore the saved BLE/audio volume after notification playback.
    """
    global _ducked_volume_state
    if _ducked_volume_state is None:
        if logger:
            logger.debug("restore skipped; no saved ducked volume state")
        return True

    saved_volume, backend = _ducked_volume_state
    _ducked_volume_state = None
    time.sleep(RESTORE_DELAY)

    if backend[0] == "bm64":
        restore_backend = ("bm64", ("up", backend[1][1], saved_volume))
        current_volume = BLE_DUCK_VOLUME_PERCENT
    else:
        restore_backend = backend
        current_volume = _get_backend_volume(backend, logger)
    if current_volume is None:
        current_volume = BLE_DUCK_VOLUME_PERCENT
    if logger:
        logger.debug("restoring BLE/audio volume from %s%% to %s%%", current_volume, saved_volume)
    _fade_audio_volume(current_volume, saved_volume, restore_backend, logger)
    if logger:
        logger.debug("volume restored: %s%%", saved_volume)
    return True


def play_sbc_notification_with_ducking(audio_file, p, logger):
    """
    Duck BLE/music volume, play SBC notification, and always restore volume.
    """
    ducked = False
    try:
        ducked = duck_ble_audio(logger)
        logger.debug("notification started: %s", audio_file)
        if play(p, audio_file, logger):
            logger.debug("notification completed: %s", audio_file)
        else:
            logger.error("notification failed: %s", audio_file)
    except Exception as error:
        logger.error("notification playback failed: %s", error, exc_info=True)
    finally:
        restore_ble_audio(logger)
        if ducked:
            logger.debug("restore executed after notification/exception")


def play(p, wav_filename, logger):
    """
    Play wav audio file
    Args:
        p: pyaudio instance required to play the audio file
        wav_filename: name of the wav file to play
        logger: logger instance used to log error/debug messages
    Returns: nothing
    """
    try:
        # open wave file
        wf = wave.open(wav_filename, 'rb')
        silence_frames = int(wf.getframerate() * AUDIO_SILENCE_TAIL_SEC)
        silence_bytes_per_frame = wf.getsampwidth() * wf.getnchannels()

        # play portion of file 'wf'
        def callback(in_data, frame_count, time_info, status):  # pylint: disable=unused-argument
            nonlocal silence_frames
            data = wf.readframes(frame_count)
            if data:
                return data, pyaudio.paContinue
            if silence_frames > 0:
                frames_to_write = min(frame_count, silence_frames)
                silence_frames -= frames_to_write
                return b"\x00" * frames_to_write * silence_bytes_per_frame, pyaudio.paContinue
            return data, pyaudio.paComplete

        # Open stream
        stream = p.open(
            format=p.get_format_from_width(wf.getsampwidth()),
            channels=wf.getnchannels(),
            rate=wf.getframerate(),
            output=True,
            frames_per_buffer=2048, # as suggested by Vantron
            stream_callback=callback
        )

        # start playing
        stream.start_stream()

        while stream.is_active():
            if global_var.STOP_PLAYBACK:
                stream.stop_stream()
                break
            time.sleep(0.1)

        # Close stream
        stream.close()
        wf.close()
        return True

    except Exception as error:
        print(f"Audio playback error: {error}")
        logger.error(f"Audio playback error: {error}", exc_info=True)
        return False

    finally:
        global_var.STOP_PLAYBACK = 0


class AudioControl(Thread):
    """
    Audio Control Class to control audio playback
    """
    def __init__(self, logger):
        super().__init__()
        self.logger = logger

    def run(self):
        logger = self.logger
        logger.info("AudioControl thread started")

        # Instantiate PyAudio and initialize PortAudio system resources
        pa_instance = pyaudio.PyAudio()

        while True:
            try:
                audio_type = global_var.PLAY_AUDIO

                if audio_type in audio_map and global_var.SOUND_ENABLE:
                    audio_clip, _switch_back = audio_map[audio_type]
                    logger.debug("playing")
                    play_sbc_notification_with_ducking(audio_clip, pa_instance, logger)

                global_var.PLAY_AUDIO = ""

                time.sleep(0.5)

            # when user presses Ctrl + C to terminate the code
            except KeyboardInterrupt:
                # Release PortAudio system resources
                print("Terminate pyaudio instance")
                pa_instance.terminate()
                sys.exit()

            except Exception as error:
                logger.error(f"AudioControl Thread Error: {error}", exc_info=True)
                time.sleep(1)
