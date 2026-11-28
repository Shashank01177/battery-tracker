# 🎧 Earphone Tracker — Windows Desktop App

Track how long you use your earphones, at what volume, and get hearing safety alerts.

## ▶️ Run It Now

```bash
cd earphone_tracker_python
python main.py
```

> All dependencies are already installed. If needed: `pip install -r requirements.txt`

## Features

| Feature | Details |
|---|---|
| **Usage Ring** | Circular progress for today's earphone hours vs daily goal |
| **Volume Gauge** | Live arc gauge, color-coded green→yellow→orange→red |
| **Session Tracking** | Auto-detects earphone connect/disconnect |
| **History Charts** | Weekly bar chart + volume trend line |
| **Sessions List** | All past sessions with time, duration, avg/peak volume |
| **Hearing Alerts** | Popup when volume > 70% for 20+ minutes |
| **Daily Limit Alert** | Popup when you exceed your daily goal |
| **Settings** | Adjust thresholds, duration, quiet hours |

## Hearing Safety Guide

| Volume | Risk | Indicator |
|---|---|---|
| 0–50% | ✅ Safe | 🟢 Green |
| 51–70% | ⚠️ Moderate | 🟡 Yellow-Green |
| 71–80% | 🔶 High | 🟠 Orange |
| 81–100% | 🚨 Dangerous | 🔴 Red |

> WHO guideline: Keep earphone volume below 60–70% and limit daily use.

## Demo Mode

If your headphones aren't detected, the app auto-runs in **Demo Mode** — 
simulating a connected device so you can explore the full UI.

## Data Storage

All data is stored locally in `earphone_data.db` (SQLite) — no cloud, no accounts.
