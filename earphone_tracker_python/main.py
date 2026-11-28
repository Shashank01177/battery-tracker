"""
main.py — Entry point for Earphone Tracker (Windows Desktop)
Run:  python main.py
"""
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

from session_manager import SessionManager
from ui.app_window import AppWindow


def main():
    sm = SessionManager()
    sm.start()

    app = AppWindow(sm)
    try:
        app.mainloop()
    finally:
        sm.stop()


if __name__ == "__main__":
    main()
