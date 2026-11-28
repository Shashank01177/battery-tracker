"""
ui/sessions_tab.py
Scrollable list of all past sessions grouped by day.
"""
import tkinter as tk
import customtkinter as ctk
from datetime import datetime
import database as db

BG     = "#0D0D0D"
CARD   = "#1A1A2E"
CARD2  = "#16213E"
ACCENT = "#7C4DFF"
SAFE   = "#4CAF50"
WARN   = "#FF9800"
DANGER = "#F44336"
TEXT   = "#FFFFFF"
SUBTEXT= "#9E9E9E"


def vol_color(v):
    if v <= 50:  return SAFE
    if v <= 70:  return "#8BC34A"
    if v <= 80:  return WARN
    return DANGER


def fmt_duration(minutes: float) -> str:
    minutes = max(minutes or 0, 0)
    h = int(minutes // 60)
    m = int(minutes % 60)
    s = int((minutes * 60) % 60)
    if h > 0:
        return f"{h}h {m}m"
    if m > 0:
        return f"{m}m {s}s"
    return f"{s}s"


class SessionsTab(ctk.CTkFrame):
    def __init__(self, parent, session_manager):
        super().__init__(parent, fg_color=BG)
        self.sm = session_manager
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        # Header
        ctk.CTkLabel(self, text="Sessions",
                     font=ctk.CTkFont("Segoe UI", 20, "bold"),
                     text_color=TEXT).grid(row=0, column=0, sticky="w", padx=20, pady=(20, 8))

        # Scrollable container
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=BG)
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))
        self.scroll.grid_columnconfigure(0, weight=1)

    def refresh(self):
        # Clear existing widgets
        for w in self.scroll.winfo_children():
            w.destroy()

        sessions = db.get_all_sessions(limit=200)
        if not sessions:
            ctk.CTkLabel(self.scroll, text="No sessions recorded yet.\nConnect your earphones to start tracking.",
                         font=ctk.CTkFont("Segoe UI", 13),
                         text_color=SUBTEXT, justify="center").grid(row=0, column=0, pady=60)
            return

        # Group by date
        from collections import OrderedDict
        groups: dict[str, list] = OrderedDict()
        for s in sessions:
            d = s["start_time"][:10]
            groups.setdefault(d, []).append(s)

        row_idx = 0
        for day, day_sessions in groups.items():
            try:
                dt = datetime.strptime(day, "%Y-%m-%d")
                day_label = dt.strftime("%A, %d %B %Y")
            except Exception:
                day_label = day

            # Day header
            ctk.CTkLabel(self.scroll, text=day_label,
                         font=ctk.CTkFont("Segoe UI", 12, "bold"),
                         text_color=ACCENT).grid(row=row_idx, column=0,
                                                  sticky="w", padx=4, pady=(14, 4))
            row_idx += 1

            for sess in day_sessions:
                self._session_row(self.scroll, sess, row_idx)
                row_idx += 1

    def _session_row(self, parent, sess, row):
        card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12)
        card.grid(row=row, column=0, sticky="ew", pady=3)
        card.grid_columnconfigure(2, weight=1)

        # Time range
        try:
            st = datetime.fromisoformat(sess["start_time"]).strftime("%I:%M %p")
            et = datetime.fromisoformat(sess["end_time"]).strftime("%I:%M %p") if sess.get("end_time") else "Active"
        except Exception:
            st, et = "?", "?"

        ctk.CTkLabel(card, text=f"{st} → {et}",
                     font=ctk.CTkFont("Segoe UI", 12, "bold"),
                     text_color=TEXT).grid(row=0, column=0, padx=14, pady=(10, 2), sticky="w")

        # Device
        device = sess.get("device_name") or "Unknown"
        ctk.CTkLabel(card, text=f"🎧 {device}",
                     font=ctk.CTkFont("Segoe UI", 11),
                     text_color=SUBTEXT).grid(row=1, column=0, padx=14, pady=(0, 10), sticky="w")

        # Duration badge
        dur = fmt_duration(sess.get("duration_minutes") or 0)
        dur_frame = ctk.CTkFrame(card, fg_color=ACCENT + "33", corner_radius=8)
        dur_frame.grid(row=0, column=1, padx=8, pady=10, rowspan=2)
        ctk.CTkLabel(dur_frame, text=dur,
                     font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=ACCENT).pack(padx=10, pady=6)

        # Volume bar
        avg_vol = sess.get("avg_volume") or 0
        peak_vol = sess.get("peak_volume") or 0
        vc = vol_color(avg_vol)

        vol_frame = ctk.CTkFrame(card, fg_color="transparent")
        vol_frame.grid(row=0, column=2, columnspan=1, padx=(0, 14), pady=8, sticky="ew", rowspan=2)

        ctk.CTkLabel(vol_frame, text=f"Avg {avg_vol:.0f}%  Peak {peak_vol:.0f}%",
                     font=ctk.CTkFont("Segoe UI", 10), text_color=SUBTEXT).pack(anchor="e")

        bar_bg = ctk.CTkFrame(vol_frame, fg_color="#2A2A3E", corner_radius=4, height=8)
        bar_bg.pack(fill="x", pady=(4, 0))
        bar_bg.update_idletasks()

        bar_fill = ctk.CTkFrame(bar_bg, fg_color=vc, corner_radius=4, height=8,
                                width=max(int((avg_vol / 100) * 100), 4))
        bar_fill.place(x=0, y=0, relheight=1, relwidth=avg_vol/100)
