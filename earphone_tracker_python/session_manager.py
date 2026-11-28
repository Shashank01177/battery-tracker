"""
session_manager.py
Orchestrates AudioMonitor callbacks → database writes → alert triggers.
"""
import threading
import time
import logging
from datetime import datetime
from typing import Optional, Callable

import database as db
from audio_monitor import AudioMonitor

logger = logging.getLogger(__name__)


class SessionManager:
    # Volume alert thresholds (can be overridden via settings)
    ALERT_VOLUME_THRESHOLD = 70.0   # %
    ALERT_DURATION_MINUTES = 20.0   # minutes at high volume before alert
    DAILY_GOAL_HOURS = 8.0

    def __init__(self):
        self.monitor = AudioMonitor()
        self._session_id: Optional[int] = None
        self._session_start: Optional[datetime] = None
        self._volume_readings: list[float] = []
        self._peak_volume: float = 0.0
        self._current_volume: float = 0.0
        self._high_volume_since: Optional[datetime] = None
        self._alerted_high_volume: bool = False
        self._alerted_daily: bool = False
        self._lock = threading.Lock()
        self._active = False

        # Callbacks for UI updates
        self.on_session_started: Optional[Callable[[str], None]] = None
        self.on_session_ended: Optional[Callable[[], None]] = None
        self.on_volume_update: Optional[Callable[[float], None]] = None
        self.on_alert: Optional[Callable[[str, str], None]] = None   # (title, message)

        # Wire up monitor callbacks
        self.monitor.on_connected = self._handle_connected
        self.monitor.on_disconnected = self._handle_disconnected
        self.monitor.on_volume_changed = self._handle_volume

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def start(self):
        db.init_db()
        self._active = True
        self.monitor.start()
        # Background thread for time-based alerts
        t = threading.Thread(target=self._alert_loop, daemon=True)
        t.start()
        logger.info("SessionManager started")

    def stop(self):
        self._active = False
        self.monitor.stop()
        if self._session_id is not None:
            self._close_session()

    @property
    def is_connected(self) -> bool:
        return self._session_id is not None

    @property
    def current_volume(self) -> float:
        return self._current_volume

    @property
    def session_elapsed_seconds(self) -> float:
        if self._session_start:
            return (datetime.now() - self._session_start).total_seconds()
        return 0.0

    def update_settings(self, volume_threshold: float, alert_minutes: float, daily_goal_hours: float):
        self.ALERT_VOLUME_THRESHOLD = volume_threshold
        self.ALERT_DURATION_MINUTES = alert_minutes
        self.DAILY_GOAL_HOURS = daily_goal_hours

    # ------------------------------------------------------------------ #
    #  Callbacks from AudioMonitor                                         #
    # ------------------------------------------------------------------ #

    def _handle_connected(self, device_name: str):
        with self._lock:
            if self._session_id is not None:
                self._close_session()
            self._session_id = db.start_session(device_name)
            self._session_start = datetime.now()
            self._volume_readings = []
            self._peak_volume = 0.0
            self._high_volume_since = None
            self._alerted_high_volume = False
            logger.info("Session started: %s (id=%s)", device_name, self._session_id)
        if self.on_session_started:
            self.on_session_started(device_name)

    def _handle_disconnected(self):
        with self._lock:
            if self._session_id is not None:
                self._close_session()
        if self.on_session_ended:
            self.on_session_ended()

    def _handle_volume(self, volume: float):
        with self._lock:
            self._current_volume = volume
            if self._session_id is not None:
                self._volume_readings.append(volume)
                if volume > self._peak_volume:
                    self._peak_volume = volume
                db.add_volume_event(self._session_id, volume)
                # Track high-volume duration
                if volume > self.ALERT_VOLUME_THRESHOLD:
                    if self._high_volume_since is None:
                        self._high_volume_since = datetime.now()
                else:
                    self._high_volume_since = None
                    self._alerted_high_volume = False
        if self.on_volume_update:
            self.on_volume_update(volume)

    # ------------------------------------------------------------------ #
    #  Internal helpers                                                    #
    # ------------------------------------------------------------------ #

    def _close_session(self):
        sid = self._session_id
        readings = self._volume_readings[:]
        peak = self._peak_volume
        self._session_id = None
        self._session_start = None
        avg = round(sum(readings) / len(readings), 1) if readings else 0.0
        db.end_session(sid, avg, peak)
        logger.info("Session ended id=%s avg=%.1f peak=%.1f", sid, avg, peak)

    def _alert_loop(self):
        while self._active:
            time.sleep(30)
            self._check_volume_alert()
            self._check_daily_alert()

    def _check_volume_alert(self):
        with self._lock:
            if self._alerted_high_volume:
                return
            if self._high_volume_since is None:
                return
            elapsed_min = (datetime.now() - self._high_volume_since).total_seconds() / 60
            if elapsed_min >= self.ALERT_DURATION_MINUTES:
                self._alerted_high_volume = True
                vol = self._current_volume
        if self.on_alert:
            self.on_alert(
                "⚠️ Volume Too High",
                f"You've been listening at {vol:.0f}% volume for over "
                f"{self.ALERT_DURATION_MINUTES:.0f} minutes.\n"
                "Risk of hearing damage. Please lower the volume."
            )

    def _check_daily_alert(self):
        if self._alerted_daily:
            return
        total_min = db.get_today_total_minutes()
        # Also add current active session
        with self._lock:
            if self._session_start:
                total_min += self.session_elapsed_seconds / 60
        if total_min >= self.DAILY_GOAL_HOURS * 60:
            self._alerted_daily = True
            if self.on_alert:
                self.on_alert(
                    "📅 Daily Usage Limit",
                    f"You've used your earphones for "
                    f"{total_min/60:.1f} hours today.\n"
                    "Consider taking a break to protect your hearing."
                )
