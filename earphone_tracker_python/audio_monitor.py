"""
audio_monitor.py
Detects headphone connection and reads volume on Windows using pycaw + comtypes.
Runs in a background thread and fires callbacks to the SessionManager.
"""
import threading
import time
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)


def _try_import_pycaw():
    try:
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume, IMMDeviceEnumerator
        from comtypes import CLSCTX_ALL, CoInitialize, CoUninitialize
        return True
    except ImportError:
        return False


class AudioMonitor:
    """
    Monitors Windows audio endpoint for headphone connection and volume.
    Uses pycaw (Windows Core Audio API wrapper).
    Falls back to simulated demo mode if pycaw is not available.
    """

    POLL_INTERVAL = 2  # seconds

    def __init__(self):
        self.on_connected: Optional[Callable[[str], None]] = None
        self.on_disconnected: Optional[Callable[[], None]] = None
        self.on_volume_changed: Optional[Callable[[float], None]] = None

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_volume: float = -1
        self._last_connected: bool = False
        self._has_pycaw = _try_import_pycaw()
        self._demo_connected = False
        self._demo_volume = 50.0

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("AudioMonitor started (pycaw=%s)", self._has_pycaw)

    def stop(self):
        self._running = False

    def get_current_volume(self) -> float:
        if self._has_pycaw:
            return self._read_volume_pycaw()
        return self._demo_volume

    def is_connected(self) -> bool:
        return self._last_connected

    # ------------------------------------------------------------------ #
    #  Internal                                                            #
    # ------------------------------------------------------------------ #

    def _loop(self):
        if self._has_pycaw:
            self._pycaw_loop()
        else:
            self._demo_loop()

    # --- pycaw path ---------------------------------------------------

    def _pycaw_loop(self):
        try:
            from comtypes import CoInitialize, CoUninitialize
            CoInitialize()
        except Exception:
            pass

        while self._running:
            try:
                connected, device_name = self._check_headphone_connected()
                volume = self._read_volume_pycaw()

                if connected != self._last_connected:
                    self._last_connected = connected
                    if connected:
                        if self.on_connected:
                            self.on_connected(device_name)
                    else:
                        if self.on_disconnected:
                            self.on_disconnected()

                if abs(volume - self._last_volume) >= 1.0:
                    self._last_volume = volume
                    if self.on_volume_changed:
                        self.on_volume_changed(volume)

            except Exception as e:
                logger.debug("AudioMonitor error: %s", e)

            time.sleep(self.POLL_INTERVAL)

    def _check_headphone_connected(self):
        """Returns (is_connected, device_name)."""
        try:
            from pycaw.pycaw import AudioUtilities
            devices = AudioUtilities.GetAllDevices()
            headphone_keywords = [
                "headphone", "headset", "earphone", "earbuds",
                "bluetooth", "airpods", "buds", "headphones"
            ]
            for dev in devices:
                name_lower = (dev.FriendlyName or "").lower()
                for kw in headphone_keywords:
                    if kw in name_lower:
                        return True, dev.FriendlyName
            # If any audio output is active (not speakers), treat as headphone
            # Fallback: check the default render endpoint description
            speakers = AudioUtilities.GetSpeakers()
            if speakers:
                props = speakers.Properties
                # Check if the endpoint is a headphone type
                # EDataFlow: eRender=0, eCapture=1; ERole: eConsole=0, eMultimedia=1, eCommunications=2
                try:
                    name = speakers.GetId()
                    # heuristic: if default device name contains headphone keywords
                    for kw in headphone_keywords:
                        if kw in (name or "").lower():
                            return True, name
                except Exception:
                    pass
            return False, "Unknown"
        except Exception:
            return False, "Unknown"

    def _read_volume_pycaw(self) -> float:
        try:
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            from comtypes import CLSCTX_ALL
            speakers = AudioUtilities.GetSpeakers()
            interface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            from ctypes import cast, POINTER
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            level = volume.GetMasterVolumeLevelScalar()
            return round(level * 100, 1)
        except Exception:
            return self._last_volume if self._last_volume >= 0 else 50.0

    # --- demo / fallback path -----------------------------------------

    def _demo_loop(self):
        """Simulates headphone events for testing without pycaw."""
        import math
        tick = 0
        logger.warning("pycaw not found — running in DEMO mode. Install requirements.txt for real monitoring.")
        while self._running:
            # Simulate: connect after 3s, disconnect after 30s, repeat
            cycle = tick % 40
            should_connect = 3 <= cycle < 35

            if should_connect != self._demo_connected:
                self._demo_connected = should_connect
                self._last_connected = should_connect
                if should_connect:
                    if self.on_connected:
                        self.on_connected("Demo Headphones")
                else:
                    if self.on_disconnected:
                        self.on_disconnected()

            if should_connect:
                # Simulate volume oscillation 40%–80%
                vol = 60 + 20 * math.sin(tick * 0.3)
                vol = round(vol, 1)
                if abs(vol - self._last_volume) >= 2.0:
                    self._last_volume = vol
                    self._demo_volume = vol
                    if self.on_volume_changed:
                        self.on_volume_changed(vol)

            tick += 1
            time.sleep(self.POLL_INTERVAL)
