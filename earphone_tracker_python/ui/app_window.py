"""
ui/app_window.py
Main application window with bottom navigation tabs.
"""
import tkinter as tk
import customtkinter as ctk
from ui.dashboard_tab import DashboardTab
from ui.history_tab import HistoryTab
from ui.sessions_tab import SessionsTab
from ui.settings_tab import SettingsTab

BG     = "#0D0D0D"
CARD   = "#1A1A2E"
ACCENT = "#7C4DFF"
TEXT   = "#FFFFFF"
SUBTEXT= "#9E9E9E"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


class AppWindow(ctk.CTk):
    def __init__(self, session_manager):
        super().__init__()
        self.sm = session_manager
        self.title("🎧 Earphone Tracker")
        self.geometry("900x680")
        self.minsize(760, 580)
        self.configure(fg_color=BG)

        # Wire alert callback
        self.sm.on_alert = self._show_alert

        self._build_layout()
        self._start_refresh()

    # ------------------------------------------------------------------ #
    #  Layout                                                              #
    # ------------------------------------------------------------------ #

    def _build_layout(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        self.grid_columnconfigure(0, weight=1)

        # Content area
        self.content = ctk.CTkFrame(self, fg_color=BG)
        self.content.grid(row=0, column=0, sticky="nsew")
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        # Tabs
        self.dashboard_tab = DashboardTab(self.content, self.sm)
        self.history_tab   = HistoryTab(self.content, self.sm)
        self.sessions_tab  = SessionsTab(self.content, self.sm)
        self.settings_tab  = SettingsTab(self.content, self.sm)

        for tab in (self.dashboard_tab, self.history_tab,
                    self.sessions_tab, self.settings_tab):
            tab.grid(row=0, column=0, sticky="nsew")

        # Bottom nav bar
        nav = ctk.CTkFrame(self, fg_color=CARD, height=60, corner_radius=0)
        nav.grid(row=1, column=0, sticky="ew")
        nav.grid_columnconfigure((0, 1, 2, 3), weight=1)

        nav_items = [
            ("🏠", "Dashboard", self.dashboard_tab),
            ("📊", "History",   self.history_tab),
            ("🕐", "Sessions",  self.sessions_tab),
            ("⚙️", "Settings",  self.settings_tab),
        ]
        self._nav_btns = []
        for col, (icon, label, tab) in enumerate(nav_items):
            btn = ctk.CTkButton(
                nav, text=f"{icon}\n{label}",
                font=ctk.CTkFont("Segoe UI", 10),
                fg_color="transparent",
                hover_color="#2A1A5E",
                text_color=SUBTEXT,
                height=58,
                corner_radius=0,
                command=lambda t=tab, b_idx=col: self._switch_tab(t, b_idx)
            )
            btn.grid(row=0, column=col, sticky="nsew")
            self._nav_btns.append(btn)

        self._switch_tab(self.dashboard_tab, 0)

    def _switch_tab(self, tab, btn_idx):
        tab.tkraise()
        for i, btn in enumerate(self._nav_btns):
            if i == btn_idx:
                btn.configure(text_color=ACCENT, fg_color="#1A1A3E")
            else:
                btn.configure(text_color=SUBTEXT, fg_color="transparent")
        # Refresh the switched tab
        if hasattr(tab, "refresh"):
            tab.refresh()

    # ------------------------------------------------------------------ #
    #  Auto-refresh                                                        #
    # ------------------------------------------------------------------ #

    def _start_refresh(self):
        self.dashboard_tab.refresh()
        self.after(1000, self._start_refresh)

    # ------------------------------------------------------------------ #
    #  Alerts                                                              #
    # ------------------------------------------------------------------ #

    def _show_alert(self, title: str, message: str):
        """Thread-safe alert dialog."""
        self.after(0, lambda: self._do_alert(title, message))

    def _do_alert(self, title: str, message: str):
        dialog = ctk.CTkToplevel(self)
        dialog.title(title)
        dialog.geometry("420x200")
        dialog.configure(fg_color="#1A1A2E")
        dialog.grab_set()
        dialog.lift()

        ctk.CTkLabel(dialog, text=title,
                     font=ctk.CTkFont("Segoe UI", 15, "bold"),
                     text_color="#FF9800").pack(pady=(20, 8))
        ctk.CTkLabel(dialog, text=message,
                     font=ctk.CTkFont("Segoe UI", 12),
                     text_color=TEXT, wraplength=380, justify="center").pack(pady=(0, 16))
        ctk.CTkButton(dialog, text="Got it", width=120, height=36,
                      fg_color=ACCENT, hover_color="#6030DD",
                      command=dialog.destroy).pack()
