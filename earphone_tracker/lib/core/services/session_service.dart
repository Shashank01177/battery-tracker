import 'dart:async';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../database/app_database.dart';
import 'audio_service.dart';
import 'alerts_service.dart';

class SessionState {
  final bool isConnected;
  final String deviceName;
  final double currentVolume;
  final double elapsedSeconds;
  final int? activeSessionId;
  final DateTime? sessionStart;

  const SessionState({
    this.isConnected = false,
    this.deviceName = '',
    this.currentVolume = 0,
    this.elapsedSeconds = 0,
    this.activeSessionId,
    this.sessionStart,
  });

  SessionState copyWith({
    bool? isConnected,
    String? deviceName,
    double? currentVolume,
    double? elapsedSeconds,
    int? activeSessionId,
    DateTime? sessionStart,
    bool clearSession = false,
  }) => SessionState(
    isConnected: isConnected ?? this.isConnected,
    deviceName: deviceName ?? this.deviceName,
    currentVolume: currentVolume ?? this.currentVolume,
    elapsedSeconds: elapsedSeconds ?? this.elapsedSeconds,
    activeSessionId: clearSession ? null : (activeSessionId ?? this.activeSessionId),
    sessionStart: clearSession ? null : (sessionStart ?? this.sessionStart),
  );
}

class SessionService extends StateNotifier<SessionState> {
  final AppDatabase _db;
  final AudioService _audio;
  final AlertsService _alerts;

  StreamSubscription? _audioSub;
  Timer? _tickTimer;
  final List<double> _volumeReadings = [];
  double _peakVolume = 0;
  DateTime? _highVolumeSince;
  bool _alertedHighVol = false;

  static const _volAlertThreshold = 70.0;
  static const _alertMinutes = 20.0;

  SessionService(this._db, this._audio, this._alerts) : super(const SessionState()) {
    _audioSub = _audio.stream.listen(_onAudioEvent);
    _tickTimer = Timer.periodic(const Duration(seconds: 1), (_) => _tick());
  }

  void _onAudioEvent(AudioEvent event) {
    switch (event) {
      case AudioConnected(:final deviceName):
        _startSession(deviceName);
      case AudioDisconnected():
        _endSession();
      case VolumeChanged(:final percent):
        _onVolume(percent);
    }
  }

  Future<void> _startSession(String deviceName) async {
    if (state.activeSessionId != null) await _endSession();
    final id = await _db.startSession(deviceName);
    _volumeReadings.clear();
    _peakVolume = 0;
    _highVolumeSince = null;
    _alertedHighVol = false;
    state = state.copyWith(
      isConnected: true,
      deviceName: deviceName,
      activeSessionId: id,
      sessionStart: DateTime.now(),
      elapsedSeconds: 0,
    );
  }

  Future<void> _endSession() async {
    final id = state.activeSessionId;
    final start = state.sessionStart;
    if (id == null || start == null) return;
    final avg = _volumeReadings.isEmpty
        ? 0.0
        : _volumeReadings.reduce((a, b) => a + b) / _volumeReadings.length;
    final dur = DateTime.now().difference(start).inSeconds / 60.0;
    await _db.endSession(id, avg, _peakVolume, dur);
    state = state.copyWith(isConnected: false, clearSession: true, elapsedSeconds: 0);
  }

  void _onVolume(double vol) {
    _volumeReadings.add(vol);
    if (vol > _peakVolume) _peakVolume = vol;
    if (state.activeSessionId != null) {
      _db.addVolumeEvent(state.activeSessionId!, vol);
    }
    // High-volume tracking
    if (vol > _volAlertThreshold) {
      _highVolumeSince ??= DateTime.now();
    } else {
      _highVolumeSince = null;
      _alertedHighVol = false;
    }
    state = state.copyWith(currentVolume: vol);
  }

  void _tick() {
    if (state.sessionStart != null) {
      final elapsed = DateTime.now().difference(state.sessionStart!).inSeconds.toDouble();
      state = state.copyWith(elapsedSeconds: elapsed);
    }
    _checkAlerts();
  }

  void _checkAlerts() {
    if (_alertedHighVol || _highVolumeSince == null) return;
    final minHigh = DateTime.now().difference(_highVolumeSince!).inMinutes;
    if (minHigh >= _alertMinutes) {
      _alertedHighVol = true;
      _alerts.showVolumeAlert(state.currentVolume, minHigh);
    }
  }

  @override
  void dispose() {
    _audioSub?.cancel();
    _tickTimer?.cancel();
    super.dispose();
  }
}

final sessionServiceProvider = StateNotifierProvider<SessionService, SessionState>((ref) {
  final db = ref.watch(appDatabaseProvider);
  final audio = ref.watch(audioServiceProvider);
  final alerts = ref.watch(alertsServiceProvider);
  return SessionService(db, audio, alerts);
});
