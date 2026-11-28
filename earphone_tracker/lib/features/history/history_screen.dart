import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:fl_chart/fl_chart.dart';
import '../../shared/theme.dart';
import '../../core/database/app_database.dart';

class HistoryScreen extends ConsumerStatefulWidget {
  const HistoryScreen({super.key});
  @override
  ConsumerState<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends ConsumerState<HistoryScreen> {
  List<Map<String, dynamic>> _weekData = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final db = ref.read(appDatabaseProvider);
    final data = await db.getWeeklyData();
    if (mounted) setState(() { _weekData = data; _loading = false; });
  }

  @override
  Widget build(BuildContext context) {
    final totalMin = _weekData.fold<double>(0, (s, d) => s + (d['total_minutes'] as double));
    final sessions = _weekData.fold<int>(0, (s, d) => s + (d['session_count'] as int));
    final daysWith = _weekData.where((d) => (d['total_minutes'] as double) > 0).length;
    final avgMin = daysWith > 0 ? totalMin / daysWith : 0.0;

    return Scaffold(
      backgroundColor: AppColors.bg,
      body: SafeArea(
        child: _loading
          ? const Center(child: CircularProgressIndicator(color: AppColors.accent))
          : RefreshIndicator(
              onRefresh: _load,
              color: AppColors.accent,
              child: SingleChildScrollView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Usage History', style: Theme.of(context).textTheme.titleLarge),
                    const SizedBox(height: 16),

                    // Summary cards
                    Row(children: [
                      _card('${(totalMin / 60).toStringAsFixed(1)}h', 'This Week', AppColors.accent),
                      const SizedBox(width: 8),
                      _card('${avgMin.toStringAsFixed(0)}m', 'Daily Avg', AppColors.safe),
                      const SizedBox(width: 8),
                      _card('$sessions', 'Sessions', AppColors.warn),
                    ]),
                    const SizedBox(height: 16),

                    // Bar chart
                    Container(
                      decoration: BoxDecoration(color: AppColors.card, borderRadius: BorderRadius.circular(16)),
                      padding: const EdgeInsets.all(16),
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        const Text('Daily Usage (minutes)',
                            style: TextStyle(color: AppColors.text, fontWeight: FontWeight.bold, fontSize: 13)),
                        const SizedBox(height: 16),
                        SizedBox(
                          height: 180,
                          child: _weekData.isEmpty
                            ? const Center(child: Text('No data yet', style: TextStyle(color: AppColors.subtext)))
                            : BarChart(_buildBarChart()),
                        ),
                      ]),
                    ),
                    const SizedBox(height: 14),

                    // Volume line chart
                    Container(
                      decoration: BoxDecoration(color: AppColors.card, borderRadius: BorderRadius.circular(16)),
                      padding: const EdgeInsets.all(16),
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        const Text('Average Volume (%)',
                            style: TextStyle(color: AppColors.text, fontWeight: FontWeight.bold, fontSize: 13)),
                        const SizedBox(height: 16),
                        SizedBox(
                          height: 140,
                          child: LineChart(_buildLineChart()),
                        ),
                      ]),
                    ),
                  ],
                ),
              ),
            ),
      ),
    );
  }

  Widget _card(String val, String label, Color color) => Expanded(
    child: Container(
      decoration: BoxDecoration(color: AppColors.card, borderRadius: BorderRadius.circular(12)),
      padding: const EdgeInsets.symmetric(vertical: 14),
      child: Column(children: [
        Text(val, style: TextStyle(color: color, fontSize: 18, fontWeight: FontWeight.bold)),
        const SizedBox(height: 2),
        Text(label, style: const TextStyle(color: AppColors.subtext, fontSize: 10)),
      ]),
    ),
  );

  BarChartData _buildBarChart() {
    final maxY = _weekData.fold<double>(10, (m, d) => d['total_minutes'] as double > m ? d['total_minutes'] as double : m);
    return BarChartData(
      alignment: BarChartAlignment.spaceAround,
      maxY: maxY * 1.3,
      barTouchData: BarTouchData(
        touchTooltipData: BarTouchTooltipData(
          getTooltipItem: (group, _, rod, __) {
            final d = _weekData[group.x];
            final v = rod.toY;
            return BarTooltipItem(
              '${d['label']}\n${v.toStringAsFixed(0)}m',
              const TextStyle(color: AppColors.text, fontSize: 12),
            );
          },
        ),
      ),
      titlesData: FlTitlesData(
        leftTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
        rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
        topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
        bottomTitles: AxisTitles(
          sideTitles: SideTitles(
            showTitles: true,
            getTitlesWidget: (val, _) {
              final i = val.toInt();
              if (i < 0 || i >= _weekData.length) return const SizedBox();
              return Text(_weekData[i]['label'], style: const TextStyle(color: AppColors.subtext, fontSize: 11));
            },
            reservedSize: 24,
          ),
        ),
      ),
      gridData: FlGridData(
        show: true,
        drawVerticalLine: false,
        getDrawingHorizontalLine: (_) => const FlLine(color: AppColors.divider, strokeWidth: 0.6),
      ),
      borderData: FlBorderData(show: false),
      barGroups: List.generate(_weekData.length, (i) {
        final min = (_weekData[i]['total_minutes'] as double);
        Color c = min == 0 ? AppColors.divider : min < 120 ? AppColors.safe : min < 300 ? AppColors.warn : AppColors.danger;
        return BarChartGroupData(x: i, barRods: [
          BarChartRodData(toY: min, color: c, width: 18, borderRadius: const BorderRadius.vertical(top: Radius.circular(6))),
        ]);
      }),
    );
  }

  LineChartData _buildLineChart() {
    final spots = List.generate(_weekData.length, (i) {
      return FlSpot(i.toDouble(), (_weekData[i]['avg_vol'] as double));
    });
    return LineChartData(
      minY: 0, maxY: 100,
      lineBarsData: [
        LineChartBarData(
          spots: spots,
          isCurved: true,
          color: AppColors.accent,
          barWidth: 2.5,
          belowBarData: BarAreaData(show: true, color: AppColors.accent.withOpacity(0.1)),
          dotData: FlDotData(
            getDotPainter: (_, __, ___, i) {
              final v = _weekData[i]['avg_vol'] as double;
              return FlDotCirclePainter(radius: 4, color: volumeColor(v), strokeWidth: 0);
            },
          ),
        ),
      ],
      extraLinesData: ExtraLinesData(horizontalLines: [
        HorizontalLine(y: 70, color: AppColors.warn.withOpacity(0.5), strokeWidth: 1,
            dashArray: [4, 4], label: HorizontalLineLabel(show: true,
                labelResolver: (_) => '70%',
                style: const TextStyle(color: AppColors.warn, fontSize: 10))),
      ]),
      titlesData: FlTitlesData(
        leftTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
        rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
        topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
        bottomTitles: AxisTitles(
          sideTitles: SideTitles(
            showTitles: true,
            getTitlesWidget: (val, _) {
              final i = val.toInt();
              if (i < 0 || i >= _weekData.length) return const SizedBox();
              return Text(_weekData[i]['label'], style: const TextStyle(color: AppColors.subtext, fontSize: 11));
            },
            reservedSize: 22,
          ),
        ),
      ),
      gridData: FlGridData(
        show: true, drawVerticalLine: false,
        getDrawingHorizontalLine: (_) => const FlLine(color: AppColors.divider, strokeWidth: 0.6),
      ),
      borderData: FlBorderData(show: false),
    );
  }
}
