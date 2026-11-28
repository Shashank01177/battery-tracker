"""
ui/history_tab.py
Weekly/Monthly bar chart of usage + summary cards.
"""
import tkinter as tk
import customtkinter as ctk
from datetime import date, timedelta
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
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


class HistoryTab(ctk.CTkFrame):
    def __init__(self, parent, session_manager):
        super().__init__(parent, fg_color=BG)
        self.sm = session_manager
        self._mode = "week"   # "week" or "month"
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(self, fg_color=BG)
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 8))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(header, text="Usage History",
                     font=ctk.CTkFont("Segoe UI", 20, "bold"),
                     text_color=TEXT).grid(row=0, column=0, sticky="w")

        toggle = ctk.CTkFrame(header, fg_color=CARD, corner_radius=10)
        toggle.grid(row=0, column=1)
        self.btn_week = ctk.CTkButton(
            toggle, text="Week", width=70, height=28,
            fg_color=ACCENT, hover_color=ACCENT,
            font=ctk.CTkFont("Segoe UI", 12),
            command=lambda: self._set_mode("week"))
        self.btn_week.grid(row=0, column=0, padx=4, pady=4)
        self.btn_month = ctk.CTkButton(
            toggle, text="Month", width=70, height=28,
            fg_color="transparent", hover_color="#2A2A4E",
            font=ctk.CTkFont("Segoe UI", 12),
            command=lambda: self._set_mode("month"))
        self.btn_month.grid(row=0, column=1, padx=(0, 4), pady=4)

        # Summary cards
        cards_frame = ctk.CTkFrame(self, fg_color=BG)
        cards_frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 8))
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.card_total   = self._summary_card(cards_frame, "Total This Week", "0h", ACCENT, 0)
        self.card_avg     = self._summary_card(cards_frame, "Daily Average", "0m", SAFE, 1)
        self.card_sessions= self._summary_card(cards_frame, "Total Sessions", "0", WARN, 2)

        # Chart
        chart_card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16)
        chart_card.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 8))
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(chart_card, text="Daily Usage (minutes)",
                     font=ctk.CTkFont("Segoe UI", 13, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=16, pady=(14, 4))

        self.fig = Figure(figsize=(6, 2.8), dpi=96, facecolor=CARD)
        self.ax  = self.fig.add_subplot(111)
        self.fig.subplots_adjust(left=0.08, right=0.98, top=0.92, bottom=0.18)
        self.chart_widget = FigureCanvasTkAgg(self.fig, master=chart_card)
        self.chart_widget.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=(0, 12))

        # Volume chart
        vol_card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16)
        vol_card.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 20))

        ctk.CTkLabel(vol_card, text="Average Volume (%)",
                     font=ctk.CTkFont("Segoe UI", 13, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=16, pady=(14, 4))

        self.fig2 = Figure(figsize=(6, 1.8), dpi=96, facecolor=CARD)
        self.ax2  = self.fig2.add_subplot(111)
        self.fig2.subplots_adjust(left=0.08, right=0.98, top=0.88, bottom=0.22)
        self.chart2_widget = FigureCanvasTkAgg(self.fig2, master=vol_card)
        self.chart2_widget.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=(0, 12))

    def _summary_card(self, parent, label, value, color, col):
        f = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12)
        f.grid(row=0, column=col, padx=4, pady=4, sticky="ew")
        v = ctk.CTkLabel(f, text=value, font=ctk.CTkFont("Segoe UI", 20, "bold"),
                         text_color=color)
        v.pack(pady=(12, 2))
        ctk.CTkLabel(f, text=label, font=ctk.CTkFont("Segoe UI", 10),
                     text_color=SUBTEXT).pack(pady=(0, 12))
        return v

    def _set_mode(self, mode):
        self._mode = mode
        if mode == "week":
            self.btn_week.configure(fg_color=ACCENT)
            self.btn_month.configure(fg_color="transparent")
        else:
            self.btn_week.configure(fg_color="transparent")
            self.btn_month.configure(fg_color=ACCENT)
        self.refresh()

    def refresh(self):
        data = db.get_weekly_data()

        labels = [d["label"] for d in data]
        minutes = [d["total_minutes"] for d in data]
        volumes = [d["avg_vol"] for d in data]

        total_min = sum(minutes)
        total_sessions = sum(d["session_count"] for d in data)
        avg_min = total_min / max(len([m for m in minutes if m > 0]), 1)

        th = int(total_min // 60)
        tm = int(total_min % 60)
        self.card_total.configure(text=f"{th}h {tm}m")
        self.card_avg.configure(text=f"{avg_min:.0f}m")
        self.card_sessions.configure(text=str(total_sessions))

        # Bar chart
        self.ax.clear()
        self.ax.set_facecolor(CARD2)
        bar_colors = []
        for m in minutes:
            if m == 0:         bar_colors.append("#333355")
            elif m < 120:      bar_colors.append(SAFE)
            elif m < 300:      bar_colors.append(WARN)
            else:              bar_colors.append(DANGER)

        bars = self.ax.bar(labels, minutes, color=bar_colors, width=0.55, zorder=2)
        self.ax.set_ylim(0, max(max(minutes) * 1.25, 60))
        self.ax.tick_params(colors=SUBTEXT, labelsize=9)
        self.ax.spines[:].set_visible(False)
        self.ax.yaxis.set_tick_params(length=0)
        self.ax.xaxis.set_tick_params(length=0)
        self.ax.set_facecolor(CARD)
        self.ax.grid(axis="y", color="#2A2A4E", linewidth=0.6, zorder=0)
        for bar, val in zip(bars, minutes):
            if val > 0:
                self.ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
                             f"{val:.0f}", ha="center", va="bottom",
                             color=TEXT, fontsize=8)
        self.fig.set_facecolor(CARD)
        self.chart_widget.draw()

        # Volume line chart
        self.ax2.clear()
        self.ax2.set_facecolor(CARD)
        vol_line_colors = [SAFE if v <= 70 else WARN if v <= 80 else DANGER for v in volumes]
        self.ax2.plot(labels, volumes, color=ACCENT, linewidth=2, marker="o",
                      markersize=5, zorder=3)
        self.ax2.axhline(70, color=WARN, linewidth=0.8, linestyle="--", alpha=0.6)
        self.ax2.set_ylim(0, 105)
        self.ax2.tick_params(colors=SUBTEXT, labelsize=9)
        self.ax2.spines[:].set_visible(False)
        self.ax2.grid(axis="y", color="#2A2A4E", linewidth=0.6, zorder=0)
        self.ax2.set_facecolor(CARD)
        self.fig2.set_facecolor(CARD)
        self.chart2_widget.draw()
