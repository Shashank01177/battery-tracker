# 🔋 Battery Tracker — Android App

A native Android app (Kotlin) that automatically monitors and records battery charging, discharging, active screen-on usage sessions, and alerts you with a customizable **Charge Target Alarm**.

---

## 📥 Direct Download & Install (APK)

- **[⬇️ Download BatteryTracker.apk (Latest Release)](https://github.com/Shashank01177/battery-tracker/releases/latest/download/BatteryTracker.apk)**
- **[⬇️ Download BatteryTracker.apk (v2.0.0)](https://github.com/Shashank01177/battery-tracker/releases/download/v2.0.0/BatteryTracker.apk)**
- **[📦 View All Releases](https://github.com/Shashank01177/battery-tracker/releases/latest)**

> **How to install on Android:** Tap the download link above on your phone, open the downloaded `BatteryTracker.apk` file, and tap **Install** (enable *"Allow from this source"* if prompted).

---

## ✨ Features

- **🔔 Charge Target Alarm (v2.0.0):** Set a desired charge percentage (50%–100% via slider or quick presets: `80%`, `85%`, `90%`, `100%`) to trigger a looping alarm sound, vibration, and heads-up notification when reached. Silence it from the in-app banner, notification button, or by unplugging the charger.
- **⚡ Charging & 100% Overcharge Tracking:** Tracks plug-in to unplug time, start % to end %, exact duration with seconds, and time kept plugged in after reaching 100%.
- **📉 Discharging Sessions:** Monitors overall battery drain between charges.
- **📱 Active Screen-On Logs (Charging & Discharging):** Tracks each individual screen-on period both while on battery and while charging (`Active Usage` and `Active Usage (Charging)`), recorded with exact seconds (`hh:mm:ss a`).
- **📁 Month → Day Folder Structure:** Organizes logs into collapsible **Month** and **Day** folders showing total charge counts and total active usage duration per day and per month.
- **📤📥 One-Click CSV Export & Import:** Exports complete battery history into a `.csv` file via the Android share sheet, and imports existing CSV backups without duplicates.
- **🔄 Reliable Background Tracking:** Automatically starts on boot and power events via `PowerConnectionReceiver` and `BootReceiver`.

---

## 🛠️ Tech Stack & Architecture

- **Language:** Kotlin
- **Architecture:** MVVM + Clean Repository Pattern
- **Local Database:** Room Database (SQLite)
- **Background Tracking:** Foreground Service (`BatteryMonitorService`) with `ACTION_BATTERY_CHANGED`, `ACTION_POWER_CONNECTED`/`DISCONNECTED`, and `ACTION_SCREEN_ON`/`OFF` receivers
- **UI:** Material Design 3, RecyclerView with ViewBinding, LiveData
- **Cloud CI/CD:** GitHub Actions workflow (`.github/workflows/build-apk.yml`) for automated cloud APK builds

---

## 📱 Installation on Android

### Option 1: Direct APK Download (Recommended)
1. Click **[Download BatteryTracker.apk (Latest)](https://github.com/Shashank01177/battery-tracker/releases/latest/download/BatteryTracker.apk)** on your Android phone.
2. Open the downloaded `.apk` file from your browser downloads or notification shade.
3. Tap **Install**.

### Option 2: Cloud Build Artifact (GitHub Actions)
1. Go to the **Actions** tab of this repository.
2. Select the latest **Build Android APK** workflow run.
3. Under **Artifacts**, download `BatteryTracker-debug-apk`, extract it, and install `app-debug.apk`.

### ⚠️ Important Settings for Background Tracking (iQOO / Vivo / Xiaomi / Samsung):
- **Enable Autostart:** Go to *Settings → Apps → Battery Tracker → Autostart → ON*.
- **Battery Optimization:** Go to *Settings → Battery → Background power consumption management → Battery Tracker → Unrestricted / Don't restrict*.
