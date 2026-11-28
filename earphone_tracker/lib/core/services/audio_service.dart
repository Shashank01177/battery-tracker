import 'dart:async';
import 'dart:io';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

// ── Audio Events ──────────────────────────────────────────────────────────────

sealed class AudioEvent {}

class AudioConnected extends AudioEvent {
  final String deviceName;
  AudioConnected(this.deviceName);
}

class AudioDisconnected extends AudioEvent {}

class VolumeChanged extends AudioEvent {
  final double percent;
  VolumeChanged(this.percent);
}

// ── Service ───────────────────────────────────────────────────────────────────

class AudioService {
  static const _method = MethodChannel('com.earphonetracker/audio');
  static const _events = EventChannel('com.earphonetracker/audio_stream');

  final _controller = StreamController<AudioEvent>.broadcast();
  StreamSubscription? _eventSub;
  Timer? _pollTimer;
  bool _lastConnected = false;
  double _lastVolume = -1;

  Stream<AudioEvent> get stream => _controller.stream;

  void start() {
    try {
      _eventSub = _events.receiveBroadcastStream().listen(
        _handleEvent,
        onError: (_) => _startPolling(),
      );
    } catch (_) {
      _startPolling();
    }
  }

  void _handleEvent(dynamic data) {
    if (data is Map) {
      final type = data['type'] as String?;
      if (type == 'connected') {
        _controller.add(AudioConnected(data['deviceName'] ?? 'Headphones'));
      } else if (type == 'disconnected') {
        _controller.add(AudioDisconnected());
      } else if (type == 'volume') {
        final vol = (data['volume'] as num?)?.toDouble() ?? 0;
        _controller.add(VolumeChanged(vol));
      }
    }
  }

  void _startPolling() {
    _pollTimer = Timer.periodic(const Duration(seconds: 2), (_) async {
      try {
        final volume = await _method.invokeMethod<double>('getVolume') ?? 0;
        final connected = await _method.invokeMethod<bool>('isConnected') ?? false;
        final deviceName = await _method.invokeMethod<String>('getDeviceName') ?? 'Headphones';

        if (connected != _lastConnected) {
          _lastConnected = connected;
          if (connected) {
            _controller.add(AudioConnected(deviceName));
          } else {
            _controller.add(AudioDisconnected());
          }
        }
        if ((volume - _lastVolume).abs() >= 1.0) {
          _lastVolume = volume;
          _controller.add(VolumeChanged(volume));
        }
      } catch (_) {}
    });
  }

  Future<double> getCurrentVolume() async {
    try {
      return await _method.invokeMethod<double>('getVolume') ?? _lastVolume;
    } catch (_) {
      return _lastVolume;
    }
  }

  void dispose() {
    _eventSub?.cancel();
    _pollTimer?.cancel();
    _controller.close();
  }
}

final audioServiceProvider = Provider<AudioService>((ref) {
  final svc = AudioService()..start();
  ref.onDispose(svc.dispose);
  return svc;
});
