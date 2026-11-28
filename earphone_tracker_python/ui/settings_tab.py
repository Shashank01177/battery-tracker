"""
ui/settings_tab.py
Settings: alert thresholds, daily goal, quiet hours.
"""
import customtkinter as ctk

BG     = "#0D0D0D"
CARD   = "#1A1A2E"
ACCENT = "#7C4DFF"
SAFE   = "#4CAF50"
WARN   = "#FF9800"
TEXT   = "#FFFFFF"
SUBTEXT= "#9E9E9E"


class SettingsTab(ctk.CTkFrame):
    def __init__(self, parent, session_manager):
        super().__init__(parent, fg_color=BG)
        self.sm = session_manager
        self.grid_columnconfigure(0, weight=1)
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(self, text="Settings",
                     font=ctk.CTkFont("Segoe UI", 20, "bold"),
                     text_color=TEXT).grid(row=0, column=0, sticky="w", padx=20, pady=(20, 16))

        # ── Volume alert ───────────────────────────────────────────────
        self._section(1, "🔔 Volume Alert Threshold")
        threshold_card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        threshold_card.grid(row=2, column=0, sticky="ew", padx=20, pady=(4, 12))
        threshold_card.grid_columnconfigure(0, weight=1)

        self.vol_slider_label = ctk.CTkLabel(threshold_card,
                                             text="Alert when volume exceeds: 70%",
                                             font=ctk.CTkFont("Segoe UI", 12), text_color=TEXT)
        self.vol_slider_label.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 4))

        self.vol_slider = ctk.CTkSlider(threshold_card, from_=40, to=100, number_of_steps=60,
                                        button_color=ACCENT, button_hover_color=ACCENT,
                                        progress_color=ACCENT, command=self._on_vol_slider)
        self.vol_slider.set(70)
        self.vol_slider.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 14))

        # ── Alert duration ─────────────────────────────────────────────
        self._section(3, "⏱ Alert After Duration")
        dur_card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        dur_card.grid(row=4, column=0, sticky="ew", padx=20, pady=(4, 12))
        dur_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(dur_card, text="Trigger alert after high volume for:",
                     font=ctk.CTkFont("Segoe UI", 12), text_color=TEXT).grid(
                         row=0, column=0, sticky="w", padx=16, pady=(14, 4))

        dur_inner = ctk.CTkFrame(dur_card, fg_color="transparent")
        dur_inner.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 14))

        self.dur_entry = ctk.CTkEntry(dur_inner, width=60, justify="center",
                                      font=ctk.CTkFont("Segoe UI", 13))
        self.dur_entry.insert(0, "20")
        self.dur_entry.pack(side="left")
        ctk.CTkLabel(dur_inner, text=" minutes",
                     font=ctk.CTkFont("Segoe UI", 12), text_color=SUBTEXT).pack(side="left")

        # ── Daily goal ─────────────────────────────────────────────────
        self._section(5, "🎯 Daily Usage Goal")
        goal_card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        goal_card.grid(row=6, column=0, sticky="ew", padx=20, pady=(4, 12))

        ctk.CTkLabel(goal_card, text="Alert when daily earphone use exceeds:",
                     font=ctk.CTkFont("Segoe UI", 12), text_color=TEXT).grid(
                         row=0, column=0, sticky="w", padx=16, pady=(14, 4))

        goal_inner = ctk.CTkFrame(goal_card, fg_color="transparent")
        goal_inner.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 14))

        self.goal_entry = ctk.CTkEntry(goal_inner, width=60, justify="center",
                                       font=ctk.CTkFont("Segoe UI", 13))
        self.goal_entry.insert(0, "8")
        self.goal_entry.pack(side="left")
        ctk.CTkLabel(goal_inner, text=" hours",
                     font=ctk.CTkFont("Segoe UI", 12), text_color=SUBTEXT).pack(side="left")

        # ── Quiet hours ────────────────────────────────────────────────
        self._section(7, "🌙 Quiet Hours (No Alerts)")
        quiet_card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        quiet_card.grid(row=8, column=0, sticky="ew", padx=20, pady=(4, 12))

        self.quiet_switch = ctk.CTkSwitch(quiet_card, text="Enable quiet hours (10 PM – 8 AM)",
                                          font=ctk.CTkFont("Segoe UI", 12),
                                          text_color=TEXT,
                                          button_color=ACCENT, button_hover_color=ACCENT,
                                          progress_color=ACCENT)
        self.quiet_switch.select()
        self.quiet_switch.pack(padx=16, pady=14)

        # ── Save button ────────────────────────────────────────────────
        ctk.CTkButton(self, text="Save Settings", width=180, height=40,
                      fg_color=ACCENT, hover_color="#6030DD",
                      font=ctk.CTkFont("Segoe UI", 13, "bold"),
                      command=self._save).grid(row=9, column=0, pady=(8, 24))

    def _section(self, row, title):
        ctk.CTkLabel(self, text=title,
                     font=ctk.CTkFont("Segoe UI", 13, "bold"),
                     text_color=ACCENT).grid(row=row, column=0, sticky="w", padx=20, pady=(4, 0))

    def _on_vol_slider(self, val):
        self.vol_slider_label.configure(text=f"Alert when volume exceeds: {val:.0f}%")

    def _save(self):
        try:
            vol_thresh = float(self.vol_slider.get())
            dur_min = float(self.dur_entry.get())
            goal_h = float(self.goal_entry.get())
            self.sm.update_settings(vol_thresh, dur_min, goal_h)
            ctk.CTkLabel(self, text="✅ Settings saved!",
                         font=ctk.CTkFont("Segoe UI", 12), text_color=SAFE).grid(
                             row=10, column=0, pady=4)
        except ValueError:
            ctk.CTkLabel(self, text="❌ Invalid values",
                         font=ctk.CTkFont("Segoe UI", 12), text_color="#F44336").grid(
                             row=10, column=0, pady=4)
