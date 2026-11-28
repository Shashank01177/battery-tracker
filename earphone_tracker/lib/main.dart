import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'app.dart';
import 'core/database/app_database.dart';
import 'core/services/session_service.dart';
import 'core/services/alerts_service.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final db = AppDatabase();
  final alerts = AlertsService();
  await alerts.init();
  runApp(
    ProviderScope(
      overrides: [
        appDatabaseProvider.overrideWithValue(db),
        alertsServiceProvider.overrideWithValue(alerts),
      ],
      child: const EarphoneTrackerApp(),
    ),
  );
}
