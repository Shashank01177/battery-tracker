"""
ui/dashboard_tab.py
Dashboard screen: circular usage ring, volume gauge, live session card, stats row.
"""
import tkinter as tk
import customtkinter as ctk
import math
from datetime import datetime
from typing import Optional
import database as db


# ── Colour palette ────────────────────────────────────────────────────────────
BG       = "#0D0D0D"
CARD     = "#1A1A2E"
CARD2    = "#16213E"
ACCENT   = "#7C4DFF"
SAFE     = "#4CAF50"
WARN     = "#FF9800"
DANGER   = "#F44336"
TEXT     = "#FFFFFF"
SUBTEXT  = "#9E9E9E"
# ─────────────────────────────────────────────────────────────────────────────


def volume_color(vol: float) -> str:
    if vol <= 50:   return SAFE
    if vol <= 70:   return "#8BC34A"
    if vol <= 80:   return WARN
    return DANGER


def volume_label(vol: float) -> str:
    if vol <= 50:   return "Safe"
    if vol <= 70:   return "Moderate"
    if vol <= 80:   return "High"
    return "Dangerous"


class DashboardTab(ctk.CTkFrame):
    GOAL_HOURS = 8.0

    def __init__(self, parent, session_manager):
        super().__init__(parent, fg_color=BG)
        self.sm = session_manager
        self._pulse_state = True
        self._build_ui()

    # ------------------------------------------------------------------ #
    #  Build                                                               #
    # ------------------------------------------------------------------ #

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)

        # ── Title ─────────────────────────────────────────────────────
        ctk.CTkLabel(self, text="🎧 Earphone Tracker",
                     font=ctk.CTkFont("Segoe UI", 22, "bold"),
                     text_color=TEXT).grid(row=0, column=0, pady=(20, 4))
        self.date_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont("Segoe UI", 13),
                                       text_color=SUBTEXT)
        self.date_label.grid(row=1, column=0, pady=(0, 16))

        # ── Top section: ring + gauge side by side ─────────────────────
        top_frame = ctk.CTkFrame(self, fg_color=BG)
        top_frame.grid(row=2, column=0, sticky="ew", padx=20)
        top_frame.grid_columnconfigure((0, 1), weight=1)

        # Circular progress ring
        ring_card = ctk.CTkFrame(top_frame, fg_color=CARD, corner_radius=16)
        ring_card.grid(row=0, column=0, padx=(0, 8), pady=4, sticky="nsew")
        ctk.CTkLabel(ring_card, text="Today's Usage",
                     font=ctk.CTkFont("Segoe UI", 13), text_color=SUBTEXT).pack(pady=(14, 4))
        self.ring_canvas = tk.Canvas(ring_card, width=160, height=160,
                                     bg=CARD, highlightthickness=0)
        self.ring_canvas.pack(pady=4)
        self.ring_time_label = ctk.CTkLabel(ring_card, text="0h 0m",
                                            font=ctk.CTkFont("Segoe UI", 15, "bold"),
                                            text_color=TEXT)
        self.ring_time_label.pack()
        self.ring_goal_label = ctk.CTkLabel(ring_card, text=f"of {self.GOAL_HOURS:.0f}h goal",
                                            font=ctk.CTkFont("Segoe UI", 11),
                                            text_color=SUBTEXT)
        self.ring_goal_label.pack(pady=(0, 14))

        # Volume gauge
        gauge_card = ctk.CTkFrame(top_frame, fg_color=CARD, corner_radius=16)
        gauge_card.grid(row=0, column=1, padx=(8, 0), pady=4, sticky="nsew")
        ctk.CTkLabel(gauge_card, text="Current Volume",
                     font=ctk.CTkFont("Segoe UI", 13), text_color=SUBTEXT).pack(pady=(14, 4))
        self.gauge_canvas = tk.Canvas(gauge_card, width=160, height=130,
                                      bg=CARD, highlightthickness=0)
        self.gauge_canvas.pack(pady=4)
        self.vol_pct_label = ctk.CTkLabel(gauge_card, text="–%",
                                          font=ctk.CTkFont("Segoe UI", 20, "bold"),
                                          text_color=TEXT)
        self.vol_pct_label.pack()
        self.vol_status_label = ctk.CTkLabel(gauge_card, text="No device",
                                             font=ctk.CTkFont("Segoe UI", 11),
                                             text_color=SUBTEXT)
        self.vol_status_label.pack(pady=(0, 14))

        # ── Active session card ────────────────────────────────────────
        self.session_card = ctk.CTkFrame(self, fg_color=CARD2, corner_radius=14)
        self.session_card.grid(row=3, column=0, sticky="ew", padx=20, pady=(12, 4))
        self.session_card.grid_columnconfigure(1, weight=1)

        self.pulse_dot = tk.Canvas(self.session_card, width=14, height=14,
                                   bg=CARD2, highlightthickness=0)
        self.pulse_dot.grid(row=0, column=0, padx=(14, 6), pady=14)
        self.session_title = ctk.CTkLabel(self.session_card, text="No device connected",
                                          font=ctk.CTkFont("Segoe UI", 13, "bold"),
                                          text_color=TEXT)
        self.session_title.grid(row=0, column=1, sticky="w")
        self.session_elapsed = ctk.CTkLabel(self.session_card, text="",
                                            font=ctk.CTkFont("Segoe UI", 12),
                                            text_color=SUBTEXT)
        self.session_elapsed.grid(row=0, column=2, padx=14)

        # ── Stats row ─────────────────────────────────────────────────
        stats_frame = ctk.CTkFrame(self, fg_color=BG)
        stats_frame.grid(row=4, column=0, sticky="ew", padx=20, pady=(12, 0))
        stats_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.stat_sessions  = self._stat_box(stats_frame, "Sessions", "0", 0)
        self.stat_avg_vol   = self._stat_box(stats_frame, "Avg Volume", "–%", 1)
        self.stat_peak_vol  = self._stat_box(stats_frame, "Peak Volume", "–%", 2)
        self.stat_safety    = self._stat_box(stats_frame, "Safety", "–", 3)

        # ── Hearing safety banner ──────────────────────────────────────
        self.safety_banner = ctk.CTkFrame(self, fg_color=SAFE + "22", corner_radius=12)
        self.safety_banner.grid(row=5, column=0, sticky="ew", padx=20, pady=(12, 20))
        self.safety_text = ctk.CTkLabel(self.safety_banner,
                                        text="🟢  Hearing is safe — volume within recommended limits",
                                        font=ctk.CTkFont("Segoe UI", 12),
                                        text_color=SAFE)
        self.safety_text.pack(pady=10)

    def _stat_box(self, parent, label, value, col):
        frame = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12)
        frame.grid(row=0, column=col, padx=4, pady=4, sticky="ew")
        val_lbl = ctk.CTkLabel(frame, text=value,
                               font=ctk.CTkFont("Segoe UI", 18, "bold"), text_color=ACCENT)
        val_lbl.pack(pady=(10, 2))
        ctk.CTkLabel(frame, text=label, font=ctk.CTkFont("Segoe UI", 10),
                     text_color=SUBTEXT).pack(pady=(0, 10))
        return val_lbl

    # ------------------------------------------------------------------ #
    #  Drawing helpers                                                     #
    # ------------------------------------------------------------------ #

    def _draw_ring(self, fraction: float, color: str):
        c = self.ring_canvas
        c.delete("all")
        x, y, r = 80, 80, 62
        # Background ring
        c.create_arc(x-r, y-r, x+r, y+r, start=90, extent=-360,
                     style="arc", outline="#2A2A3E", width=10)
        # Progress arc
        extent = -min(fraction, 1.0) * 360
        if abs(extent) > 1:
            c.create_arc(x-r, y-r, x+r, y+r, start=90, extent=extent,
                         style="arc", outline=color, width=10)

    def _draw_gauge(self, vol: float, color: str):
        c = self.gauge_canvas
        c.delete("all")
        x, y, r = 80, 95, 62
        # Background arc (180°)
        c.create_arc(x-r, y-r, x+r, y+r, start=180, extent=180,
                     style="arc", outline="#2A2A3E", width=12)
        # Volume arc
        extent = (vol / 100.0) * 180
        if extent > 0:
            c.create_arc(x-r, y-r, x+r, y+r, start=180, extent=extent,
                         style="arc", outline=color, width=12)
        # Needle
        angle_deg = 180 + (vol / 100.0) * 180
        angle_rad = math.radians(angle_deg)
        nx = x + (r - 14) * math.cos(angle_rad)
        ny = y - (r - 14) * math.sin(angle_rad)
        c.create_oval(nx-5, ny-5, nx+5, ny+5, fill=color, outline="")

    def _draw_pulse(self, active: bool):
        c = self.pulse_dot
        c.delete("all")
        color = SAFE if active else "#555555"
        c.create_oval(2, 2, 12, 12, fill=color, outline="")

    # ------------------------------------------------------------------ #
    #  Refresh (called every second from main window)                      #
    # ------------------------------------------------------------------ #

    def refresh(self):
        now = datetime.now()
        self.date_label.configure(text=now.strftime("%A, %d %B %Y"))

        stats = db.get_today_stats()
        connected = self.sm.is_connected
        vol = self.sm.current_volume

        # Accumulate active session minutes
        total_min = stats["total_minutes"]
        if connected:
            total_min += self.sm.session_elapsed_seconds / 60

        # Ring
        fraction = total_min / (self.GOAL_HOURS * 60)
        ring_color = ACCENT if fraction < 0.9 else DANGER
        self._draw_ring(fraction, ring_color)
        h = int(total_min // 60)
        m = int(total_min % 60)
        self.ring_time_label.configure(text=f"{h}h {m}m")

        # Volume gauge
        if connected:
            vc = volume_color(vol)
            self._draw_gauge(vol, vc)
            self.vol_pct_label.configure(text=f"{vol:.0f}%", text_color=vc)
            self.vol_status_label.configure(text=volume_label(vol), text_color=vc)
        else:
            self._draw_gauge(0, "#555555")
            self.vol_pct_label.configure(text="–%", text_color=SUBTEXT)
            self.vol_status_label.configure(text="No device", text_color=SUBTEXT)

        # Session card
        self._pulse_state = not self._pulse_state
        self._draw_pulse(connected and self._pulse_state)
        if connected:
            secs = int(self.sm.session_elapsed_seconds)
            self.session_title.configure(text=f"🎧 Session Active")
            em = secs // 60
            es = secs % 60
            self.session_elapsed.configure(text=f"{em:02d}:{es:02d}")
        else:
            self.session_title.configure(text="No device connected")
            self.session_elapsed.configure(text="")

        # Stats row
        self.stat_sessions.configure(text=str(stats["session_count"]))
        self.stat_avg_vol.configure(text=f"{stats['avg_volume']:.0f}%")
        self.stat_peak_vol.configure(text=f"{stats['peak_volume']:.0f}%")

        # Safety banner
        if connected and vol > 85:
            self.safety_banner.configure(fg_color=DANGER + "22")
            self.safety_text.configure(text="🔴  Dangerous volume — risk of hearing damage!", text_color=DANGER)
            self.stat_safety.configure(text="Danger")
        elif connected and vol > 70:
            self.safety_banner.configure(fg_color=WARN + "22")
            self.safety_text.configure(text="🟠  High volume — keep sessions short", text_color=WARN)
            self.stat_safety.configure(text="High")
        elif connected and vol > 50:
            self.safety_banner.configure(fg_color=WARN + "11")
            self.safety_text.configure(text="🟡  Moderate volume — stay mindful of time", text_color=WARN)
            self.stat_safety.configure(text="Moderate")
        else:
            self.safety_banner.configure(fg_color=SAFE + "22")
            self.safety_text.configure(text="🟢  Hearing is safe — volume within recommended limits", text_color=SAFE)
            self.stat_safety.configure(text="Safe")
