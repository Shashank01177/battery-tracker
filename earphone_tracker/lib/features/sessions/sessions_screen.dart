import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../shared/theme.dart';
import '../../core/database/app_database.dart';

class SessionsScreen extends ConsumerStatefulWidget {
  const SessionsScreen({super.key});
  @override
  ConsumerState<SessionsScreen> createState() => _SessionsScreenState();
}

class _SessionsScreenState extends ConsumerState<SessionsScreen> {
  List<Session> _sessions = [];
  bool _loading = true;

  @override
  void initState() { super.initState(); _load(); }

  Future<void> _load() async {
    final db = ref.read(appDatabaseProvider);
    final rows = await db.getAllSessions(limit: 200);
    if (mounted) setState(() { _sessions = rows; _loading = false; });
  }

  @override
  Widget build(BuildContext context) {
    // Group by date
    final Map<String, List<Session>> groups = {};
    for (final s in _sessions) {
      final d = s.startTime.substring(0, 10);
      groups.putIfAbsent(d, () => []).add(s);
    }

    return Scaffold(
      backgroundColor: AppColors.bg,
      body: SafeArea(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 8),
            child: Text('Sessions', style: Theme.of(context).textTheme.titleLarge),
          ),
          Expanded(
            child: _loading
              ? const Center(child: CircularProgressIndicator(color: AppColors.accent))
              : _sessions.isEmpty
                ? Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
                    const Icon(Icons.headphones_outlined, color: AppColors.subtext, size: 56),
                    const SizedBox(height: 12),
                    const Text('No sessions yet', style: TextStyle(color: AppColors.subtext, fontSize: 16)),
                    const SizedBox(height: 6),
                    const Text('Connect your earphones to start tracking',
                        style: TextStyle(color: AppColors.subtext, fontSize: 12)),
                  ]))
                : RefreshIndicator(
                    onRefresh: _load,
                    color: AppColors.accent,
                    child: ListView(
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      children: groups.entries.map((e) => Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Padding(
                            padding: const EdgeInsets.symmetric(vertical: 10),
                            child: Text(_formatDayHeader(e.key),
                                style: const TextStyle(color: AppColors.accent, fontWeight: FontWeight.bold, fontSize: 13)),
                          ),
                          ...e.value.map((s) => _SessionRow(session: s)),
                        ],
                      )).toList(),
                    ),
                  ),
          ),
        ]),
      ),
    );
  }

  String _formatDayHeader(String dateStr) {
    try {
      final d = DateTime.parse(dateStr);
      final now = DateTime.now();
      if (d.year == now.year && d.month == now.month && d.day == now.day) return 'Today';
      if (d.year == now.year && d.month == now.month && d.day == now.day - 1) return 'Yesterday';
      const days = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
      const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
      return '${days[d.weekday - 1]}, ${d.day} ${months[d.month - 1]}';
    } catch (_) { return dateStr; }
  }
}

class _SessionRow extends StatelessWidget {
  final Session session;
  const _SessionRow({required this.session});

  @override
  Widget build(BuildContext context) {
    final avg = session.avgVolume;
    final peak = session.peakVolume;
    final dur = session.durationMinutes;
    final vc = volumeColor(avg);

    final startFmt = _fmtTime(session.startTime);
    final endFmt = session.endTime != null ? _fmtTime(session.endTime!) : 'Active';
    final durStr = _fmtDur(dur);

    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      decoration: BoxDecoration(color: AppColors.card, borderRadius: BorderRadius.circular(14)),
      padding: const EdgeInsets.all(14),
      child: Row(children: [
        // Left: time + device
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('$startFmt → $endFmt',
              style: const TextStyle(color: AppColors.text, fontWeight: FontWeight.w600, fontSize: 13)),
          const SizedBox(height: 4),
          Row(children: [
            const Icon(Icons.headphones, color: AppColors.subtext, size: 13),
            const SizedBox(width: 4),
            Text(session.deviceName, style: const TextStyle(color: AppColors.subtext, fontSize: 12)),
          ]),
          const SizedBox(height: 8),
          // Volume bar
          Row(children: [
            Expanded(
              child: ClipRRect(
                borderRadius: BorderRadius.circular(4),
                child: LinearProgressIndicator(
                  value: avg / 100,
                  backgroundColor: AppColors.divider,
                  color: vc,
                  minHeight: 6,
                ),
              ),
            ),
            const SizedBox(width: 8),
            Text('avg ${avg.toStringAsFixed(0)}%  peak ${peak.toStringAsFixed(0)}%',
                style: const TextStyle(color: AppColors.subtext, fontSize: 10)),
          ]),
        ])),
        const SizedBox(width: 10),
        // Duration badge
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
          decoration: BoxDecoration(
            color: AppColors.accent.withOpacity(0.18),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Text(durStr,
              style: const TextStyle(color: AppColors.accent, fontWeight: FontWeight.bold, fontSize: 12)),
        ),
      ]),
    );
  }

  String _fmtTime(String iso) {
    try {
      final d = DateTime.parse(iso);
      final h = d.hour % 12 == 0 ? 12 : d.hour % 12;
      final m = d.minute.toString().padLeft(2, '0');
      final ampm = d.hour < 12 ? 'AM' : 'PM';
      return '$h:$m $ampm';
    } catch (_) { return '?'; }
  }

  String _fmtDur(double min) {
    min = min.clamp(0, double.infinity);
    final h = min ~/ 60;
    final m = (min % 60).toInt();
    if (h > 0) return '${h}h ${m}m';
    if (m > 0) return '${m}m';
    return '${(min * 60).toInt()}s';
  }
}
