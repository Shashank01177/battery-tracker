import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'dart:math' as math;
import '../../shared/theme.dart';
import '../../core/services/session_service.dart';
import '../../core/database/app_database.dart';

class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});
  @override
  ConsumerState<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends ConsumerState<DashboardScreen>
    with TickerProviderStateMixin {
  late AnimationController _pulseCtrl;
  Map<String, dynamic> _todayStats = {};
  static const double _goalHours = 8.0;

  @override
  void initState() {
    super.initState();
    _pulseCtrl = AnimationController(vsync: this, duration: const Duration(seconds: 1))
      ..repeat(reverse: true);
    _loadStats();
  }

  Future<void> _loadStats() async {
    final db = ref.read(appDatabaseProvider);
    final stats = await db.getTodayStats();
    if (mounted) setState(() => _todayStats = stats);
  }

  @override
  void dispose() {
    _pulseCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(sessionServiceProvider);
    // Reload stats when session state changes
    ref.listen(sessionServiceProvider, (_, __) => _loadStats());

    final totalMin = (_todayStats['total_minutes'] as double? ?? 0) +
        (session.isConnected ? session.elapsedSeconds / 60 : 0);
    final vol = session.currentVolume;
    final vc = volumeColor(vol);

    return Scaffold(
      backgroundColor: AppColors.bg,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // ── Header ───────────────────────────────────────────────
              Row(children: [
                const Icon(Icons.headphones, color: AppColors.accent, size: 28),
                const SizedBox(width: 10),
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('Earphone Tracker',
                      style: Theme.of(context).textTheme.titleLarge),
                  Text(_formattedDate(),
                      style: const TextStyle(color: AppColors.subtext, fontSize: 12)),
                ]),
              ]),
              const SizedBox(height: 20),

              // ── Ring + Gauge Row ──────────────────────────────────────
              Row(children: [
                Expanded(child: _UsageRing(totalMin: totalMin, goalHours: _goalHours)),
                const SizedBox(width: 12),
                Expanded(child: _VolumeGauge(
                  volume: vol,
                  color: vc,
                  isConnected: session.isConnected,
                )),
              ]),
              const SizedBox(height: 14),

              // ── Active Session Card ───────────────────────────────────
              _SessionCard(session: session, pulseCtrl: _pulseCtrl),
              const SizedBox(height: 14),

              // ── Stats Row ─────────────────────────────────────────────
              _StatsRow(stats: _todayStats),
              const SizedBox(height: 14),

              // ── Safety Banner ─────────────────────────────────────────
              _SafetyBanner(volume: vol, isConnected: session.isConnected),
            ],
          ),
        ),
      ),
    );
  }

  String _formattedDate() {
    final d = DateTime.now();
    const days = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
    const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    return '${days[d.weekday-1]}, ${d.day} ${months[d.month-1]} ${d.year}';
  }
}

// ── Usage Ring ────────────────────────────────────────────────────────────────

class _UsageRing extends StatelessWidget {
  final double totalMin;
  final double goalHours;
  const _UsageRing({required this.totalMin, required this.goalHours});

  @override
  Widget build(BuildContext context) {
    final fraction = (totalMin / (goalHours * 60)).clamp(0.0, 1.0);
    final h = totalMin ~/ 60;
    final m = (totalMin % 60).toInt();
    return Container(
      decoration: BoxDecoration(color: AppColors.card, borderRadius: BorderRadius.circular(16)),
      padding: const EdgeInsets.all(16),
      child: Column(children: [
        Text("Today's Usage", style: const TextStyle(color: AppColors.subtext, fontSize: 12)),
        const SizedBox(height: 10),
        SizedBox(
          width: 120, height: 120,
          child: CustomPaint(
            painter: _RingPainter(fraction: fraction, color: fraction > 0.9 ? AppColors.danger : AppColors.accent),
            child: Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
              Text('${h}h ${m}m', style: const TextStyle(color: AppColors.text, fontSize: 14, fontWeight: FontWeight.bold)),
              Text('of ${goalHours.toInt()}h', style: const TextStyle(color: AppColors.subtext, fontSize: 11)),
            ])),
          ),
        ),
      ]),
    );
  }
}

class _RingPainter extends CustomPainter {
  final double fraction;
  final Color color;
  _RingPainter({required this.fraction, required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = (size.width - 16) / 2;
    final bgPaint = Paint()
      ..color = AppColors.divider
      ..style = PaintingStyle.stroke
      ..strokeWidth = 10
      ..strokeCap = StrokeCap.round;
    final fgPaint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 10
      ..strokeCap = StrokeCap.round;
    canvas.drawCircle(center, radius, bgPaint);
    if (fraction > 0) {
      canvas.drawArc(
        Rect.fromCircle(center: center, radius: radius),
        -math.pi / 2,
        fraction * 2 * math.pi,
        false, fgPaint,
      );
    }
  }

  @override
  bool shouldRepaint(_RingPainter old) => old.fraction != fraction || old.color != color;
}

// ── Volume Gauge ──────────────────────────────────────────────────────────────

class _VolumeGauge extends StatelessWidget {
  final double volume;
  final Color color;
  final bool isConnected;
  const _VolumeGauge({required this.volume, required this.color, required this.isConnected});

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(color: AppColors.card, borderRadius: BorderRadius.circular(16)),
      padding: const EdgeInsets.all(16),
      child: Column(children: [
        const Text('Current Volume', style: TextStyle(color: AppColors.subtext, fontSize: 12)),
        const SizedBox(height: 10),
        SizedBox(
          width: 120, height: 80,
          child: CustomPaint(
            painter: _GaugePainter(fraction: volume / 100, color: isConnected ? color : AppColors.divider),
          ),
        ),
        const SizedBox(height: 4),
        Text(
          isConnected ? '${volume.toStringAsFixed(0)}%' : '–%',
          style: TextStyle(color: isConnected ? color : AppColors.subtext, fontSize: 20, fontWeight: FontWeight.bold),
        ),
        Text(
          isConnected ? volumeLabel(volume) : 'No device',
          style: TextStyle(color: isConnected ? color : AppColors.subtext, fontSize: 11),
        ),
      ]),
    );
  }
}

class _GaugePainter extends CustomPainter {
  final double fraction;
  final Color color;
  _GaugePainter({required this.fraction, required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height);
    final radius = size.width / 2 - 8;
    final bgPaint = Paint()
      ..color = AppColors.divider
      ..style = PaintingStyle.stroke
      ..strokeWidth = 12
      ..strokeCap = StrokeCap.round;
    final fgPaint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 12
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(Rect.fromCircle(center: center, radius: radius), math.pi, math.pi, false, bgPaint);
    if (fraction > 0) {
      canvas.drawArc(Rect.fromCircle(center: center, radius: radius), math.pi, fraction * math.pi, false, fgPaint);
    }
  }

  @override
  bool shouldRepaint(_GaugePainter old) => old.fraction != fraction || old.color != color;
}

// ── Session Card ──────────────────────────────────────────────────────────────

class _SessionCard extends StatelessWidget {
  final SessionState session;
  final AnimationController pulseCtrl;
  const _SessionCard({required this.session, required this.pulseCtrl});

  @override
  Widget build(BuildContext context) {
    final secs = session.elapsedSeconds.toInt();
    final m = secs ~/ 60;
    final s = secs % 60;
    return Container(
      decoration: BoxDecoration(color: AppColors.card2, borderRadius: BorderRadius.circular(14)),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Row(children: [
        AnimatedBuilder(
          animation: pulseCtrl,
          builder: (_, __) => Container(
            width: 12, height: 12,
            decoration: BoxDecoration(
              color: session.isConnected
                  ? AppColors.safe.withOpacity(0.5 + 0.5 * pulseCtrl.value)
                  : AppColors.subtext,
              shape: BoxShape.circle,
            ),
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Text(
            session.isConnected ? '🎧 ${session.deviceName}' : 'No device connected',
            style: const TextStyle(color: AppColors.text, fontWeight: FontWeight.w600, fontSize: 13),
          ),
        ),
        if (session.isConnected)
          Text(
            '${m.toString().padLeft(2, '0')}:${s.toString().padLeft(2, '0')}',
            style: const TextStyle(color: AppColors.accent, fontWeight: FontWeight.bold, fontSize: 15),
          ),
      ]),
    );
  }
}

// ── Stats Row ─────────────────────────────────────────────────────────────────

class _StatsRow extends StatelessWidget {
  final Map<String, dynamic> stats;
  const _StatsRow({required this.stats});

  @override
  Widget build(BuildContext context) {
    return Row(children: [
      _stat('${stats['session_count'] ?? 0}', 'Sessions', AppColors.accent),
      const SizedBox(width: 8),
      _stat('${(stats['avg_volume'] as double? ?? 0).toStringAsFixed(0)}%', 'Avg Vol', AppColors.safe),
      const SizedBox(width: 8),
      _stat('${(stats['peak_volume'] as double? ?? 0).toStringAsFixed(0)}%', 'Peak Vol', AppColors.warn),
    ]);
  }

  Widget _stat(String val, String label, Color color) => Expanded(
    child: Container(
      decoration: BoxDecoration(color: AppColors.card, borderRadius: BorderRadius.circular(12)),
      padding: const EdgeInsets.symmetric(vertical: 12),
      child: Column(children: [
        Text(val, style: TextStyle(color: color, fontSize: 18, fontWeight: FontWeight.bold)),
        const SizedBox(height: 2),
        Text(label, style: const TextStyle(color: AppColors.subtext, fontSize: 10)),
      ]),
    ),
  );
}

// ── Safety Banner ─────────────────────────────────────────────────────────────

class _SafetyBanner extends StatelessWidget {
  final double volume;
  final bool isConnected;
  const _SafetyBanner({required this.volume, required this.isConnected});

  @override
  Widget build(BuildContext context) {
    final Color bg;
    final Color fg;
    final String msg;
    if (isConnected && volume > 85) {
      bg = AppColors.danger.withOpacity(0.12);
      fg = AppColors.danger;
      msg = '🔴  Dangerous volume — risk of hearing damage!';
    } else if (isConnected && volume > 70) {
      bg = AppColors.warn.withOpacity(0.12);
      fg = AppColors.warn;
      msg = '🟠  High volume — keep sessions short';
    } else if (isConnected && volume > 50) {
      bg = AppColors.warn.withOpacity(0.07);
      fg = AppColors.warn;
      msg = '🟡  Moderate — stay mindful of time';
    } else {
      bg = AppColors.safe.withOpacity(0.12);
      fg = AppColors.safe;
      msg = '🟢  Hearing is safe — volume within limits';
    }
    return Container(
      width: double.infinity,
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(12)),
      padding: const EdgeInsets.all(14),
      child: Text(msg, style: TextStyle(color: fg, fontSize: 13), textAlign: TextAlign.center),
    );
  }
}
