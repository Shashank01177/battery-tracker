import 'package:drift/drift.dart';
import 'package:drift_flutter/drift_flutter.dart';

part 'app_database.g.dart';

// ── Tables ────────────────────────────────────────────────────────────────────

class Sessions extends Table {
  IntColumn get id => integer().autoIncrement()();
  TextColumn get startTime => text()();
  TextColumn get endTime => text().nullable()();
  TextColumn get deviceName => text().withDefault(const Constant('Unknown'))();
  RealColumn get avgVolume => real().withDefault(const Constant(0))();
  RealColumn get peakVolume => real().withDefault(const Constant(0))();
  RealColumn get durationMinutes => real().withDefault(const Constant(0))();
}

class VolumeEvents extends Table {
  IntColumn get id => integer().autoIncrement()();
  IntColumn get sessionId => integer().references(Sessions, #id)();
  TextColumn get timestamp => text()();
  RealColumn get volumePercent => real()();
}

// ── Database ──────────────────────────────────────────────────────────────────

@DriftDatabase(tables: [Sessions, VolumeEvents])
class AppDatabase extends _$AppDatabase {
  AppDatabase() : super(_openConnection());

  @override
  int get schemaVersion => 1;

  static QueryExecutor _openConnection() {
    return driftDatabase(name: 'earphone_tracker');
  }

  // ── Session queries ──────────────────────────────────────────────────

  Future<int> startSession(String deviceName) =>
      into(sessions).insert(SessionsCompanion.insert(
        startTime: DateTime.now().toIso8601String(),
        deviceName: Value(deviceName),
      ));

  Future<void> endSession(int id, double avg, double peak, double durationMin) =>
      (update(sessions)..where((s) => s.id.equals(id))).write(
        SessionsCompanion(
          endTime: Value(DateTime.now().toIso8601String()),
          avgVolume: Value(avg),
          peakVolume: Value(peak),
          durationMinutes: Value(durationMin),
        ),
      );

  Future<void> addVolumeEvent(int sessionId, double volume) =>
      into(volumeEvents).insert(VolumeEventsCompanion.insert(
        sessionId: sessionId,
        timestamp: DateTime.now().toIso8601String(),
        volumePercent: volume,
      ));

  Future<List<Session>> getTodaySessions() {
    final today = DateTime.now();
    final prefix = '${today.year}-${today.month.toString().padLeft(2,'0')}-${today.day.toString().padLeft(2,'0')}';
    return (select(sessions)
          ..where((s) => s.startTime.like('$prefix%'))
          ..orderBy([(s) => OrderingTerm.desc(s.startTime)]))
        .get();
  }

  Future<List<Session>> getAllSessions({int limit = 100}) =>
      (select(sessions)
            ..where((s) => s.endTime.isNotNull())
            ..orderBy([(s) => OrderingTerm.desc(s.startTime)])
            ..limit(limit))
          .get();

  Stream<List<Session>> watchTodaySessions() {
    final today = DateTime.now();
    final prefix = '${today.year}-${today.month.toString().padLeft(2,'0')}-${today.day.toString().padLeft(2,'0')}';
    return (select(sessions)
          ..where((s) => s.startTime.like('$prefix%'))
          ..orderBy([(s) => OrderingTerm.desc(s.startTime)]))
        .watch();
  }

  Future<Map<String, dynamic>> getTodayStats() async {
    final today = DateTime.now();
    final prefix = '${today.year}-${today.month.toString().padLeft(2,'0')}-${today.day.toString().padLeft(2,'0')}';
    final rows = await (select(sessions)
          ..where((s) => s.startTime.like('$prefix%') & s.endTime.isNotNull()))
        .get();
    final totalMin = rows.fold<double>(0, (sum, s) => sum + s.durationMinutes);
    final vols = rows.map((s) => s.avgVolume).where((v) => v > 0).toList();
    final peaks = rows.map((s) => s.peakVolume).toList();
    return {
      'total_minutes': totalMin,
      'session_count': rows.length,
      'avg_volume': vols.isEmpty ? 0.0 : vols.reduce((a, b) => a + b) / vols.length,
      'peak_volume': peaks.isEmpty ? 0.0 : peaks.reduce((a, b) => a > b ? a : b),
    };
  }

  Future<List<Map<String, dynamic>>> getWeeklyData() async {
    final now = DateTime.now();
    final result = <Map<String, dynamic>>[];
    for (int i = 6; i >= 0; i--) {
      final d = now.subtract(Duration(days: i));
      final prefix = '${d.year}-${d.month.toString().padLeft(2,'0')}-${d.day.toString().padLeft(2,'0')}';
      final rows = await (select(sessions)
            ..where((s) => s.startTime.like('$prefix%') & s.endTime.isNotNull()))
          .get();
      final totalMin = rows.fold<double>(0, (sum, s) => sum + s.durationMinutes);
      final vols = rows.map((s) => s.avgVolume).where((v) => v > 0).toList();
      result.add({
        'date': prefix,
        'label': _dayLabel(d),
        'total_minutes': totalMin,
        'avg_vol': vols.isEmpty ? 0.0 : vols.reduce((a, b) => a + b) / vols.length,
        'session_count': rows.length,
      });
    }
    return result;
  }

  String _dayLabel(DateTime d) {
    const days = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
    return days[d.weekday - 1];
  }
}

// Provider
import 'package:flutter_riverpod/flutter_riverpod.dart';
final appDatabaseProvider = Provider<AppDatabase>((ref) => throw UnimplementedError());
