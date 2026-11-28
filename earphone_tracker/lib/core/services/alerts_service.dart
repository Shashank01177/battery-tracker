import 'dart:io';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

class AlertsService {
  final _plugin = FlutterLocalNotificationsPlugin();
  bool _quietHours = true;

  Future<void> init() async {
    const android = AndroidInitializationSettings('@mipmap/ic_launcher');
    const settings = InitializationSettings(android: android);
    await _plugin.initialize(settings);
  }

  bool get _isQuietHour {
    if (!_quietHours) return false;
    final h = DateTime.now().hour;
    return h >= 22 || h < 8;
  }

  Future<void> showVolumeAlert(double volume, int minutes) async {
    if (_isQuietHour) return;
    await _plugin.show(
      1,
      '⚠️ Volume Too High',
      'You\'ve been at ${volume.toStringAsFixed(0)}% volume for $minutes minutes. Lower it to protect your hearing.',
      const NotificationDetails(
        android: AndroidNotificationDetails(
          'volume_alerts',
          'Volume Alerts',
          channelDescription: 'Alerts when volume is dangerously high',
          importance: Importance.high,
          priority: Priority.high,
          icon: '@mipmap/ic_launcher',
        ),
      ),
    );
  }

  Future<void> showDailyLimitAlert(double hoursUsed) async {
    if (_isQuietHour) return;
    await _plugin.show(
      2,
      '📅 Daily Usage Limit',
      'You\'ve used your earphones for ${hoursUsed.toStringAsFixed(1)} hours today. Consider taking a break.',
      const NotificationDetails(
        android: AndroidNotificationDetails(
          'daily_alerts',
          'Daily Limit Alerts',
          channelDescription: 'Alerts for daily earphone usage limits',
          importance: Importance.defaultImportance,
          priority: Priority.defaultPriority,
          icon: '@mipmap/ic_launcher',
        ),
      ),
    );
  }
}

final alertsServiceProvider = Provider<AlertsService>((ref) => throw UnimplementedError());
