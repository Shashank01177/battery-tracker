# 🎧 Earphone Tracker — Flutter App (Android + Windows)

A single Flutter codebase that tracks earphone usage, volume, and hearing safety on both Android and Windows.

## Project Structure

```
earphone_tracker/
├── lib/
│   ├── main.dart                    # Entry point
│   ├── app.dart                     # Navigation shell
│   ├── shared/theme.dart            # Dark theme + colors
│   ├── core/
│   │   ├── database/app_database.dart   # SQLite (drift)
│   │   └── services/
│   │       ├── audio_service.dart       # Platform channel bridge
│   │       ├── session_service.dart     # Session orchestration
│   │       └── alerts_service.dart      # Notifications
│   └── features/
│       ├── dashboard/dashboard_screen.dart
│       ├── history/history_screen.dart
│       └── sessions/sessions_screen.dart
├── android/app/src/main/kotlin/com/earphonetracker/
│   └── AudioPlugin.kt               # Kotlin: headphone detection + volume
└── pubspec.yaml
```

## Setup & Build

### Prerequisites
1. Install Flutter SDK: https://docs.flutter.dev/get-started/install/windows
2. Install Android Studio (for Android builds)
3. Enable Android/Windows targets:
   ```bash
   flutter config --enable-windows-desktop
   flutter doctor
   ```

### Generate database code
```bash
cd earphone_tracker
flutter pub get
dart run build_runner build --delete-conflicting-outputs
```

### Run on Android (phone connected via USB)
```bash
flutter run -d android
```

### Run on Windows (desktop)
```bash
flutter run -d windows
```

### Build APK (for phone)
```bash
flutter build apk --release
# APK at: build/app/outputs/flutter-apk/app-release.apk
```

### Build Windows exe
```bash
flutter build windows --release
# EXE at: build/windows/x64/runner/Release/
```

## Features
- 🏠 **Dashboard** — usage ring, volume gauge, live session, safety banner
- 📊 **History** — weekly bar chart, volume trend, summary stats
- 🕐 **Sessions** — full list of past sessions grouped by day
- 🔔 **Alerts** — system notifications for unsafe volume + daily limit

## Note
> While Flutter is being set up, use the Python app (`earphone_tracker_python/`) which works right now on Windows.
