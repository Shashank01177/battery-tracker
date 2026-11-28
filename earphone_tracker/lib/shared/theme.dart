import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class AppColors {
  static const bg       = Color(0xFF0D0D0D);
  static const card     = Color(0xFF1A1A2E);
  static const card2    = Color(0xFF16213E);
  static const accent   = Color(0xFF7C4DFF);
  static const safe     = Color(0xFF4CAF50);
  static const moderate = Color(0xFF8BC34A);
  static const warn     = Color(0xFFFF9800);
  static const danger   = Color(0xFFF44336);
  static const text     = Color(0xFFFFFFFF);
  static const subtext  = Color(0xFF9E9E9E);
  static const divider  = Color(0xFF2A2A3E);
}

Color volumeColor(double vol) {
  if (vol <= 50) return AppColors.safe;
  if (vol <= 70) return AppColors.moderate;
  if (vol <= 85) return AppColors.warn;
  return AppColors.danger;
}

String volumeLabel(double vol) {
  if (vol <= 50) return 'Safe';
  if (vol <= 70) return 'Moderate';
  if (vol <= 85) return 'High';
  return 'Dangerous';
}

class AppTheme {
  static ThemeData get darkTheme => ThemeData(
        brightness: Brightness.dark,
        scaffoldBackgroundColor: AppColors.bg,
        colorScheme: const ColorScheme.dark(
          primary: AppColors.accent,
          surface: AppColors.card,
          onPrimary: Colors.white,
          onSurface: AppColors.text,
        ),
        cardColor: AppColors.card,
        dividerColor: AppColors.divider,
        textTheme: GoogleFonts.interTextTheme(ThemeData.dark().textTheme).copyWith(
          bodyLarge: GoogleFonts.inter(color: AppColors.text),
          bodyMedium: GoogleFonts.inter(color: AppColors.subtext),
          titleLarge: GoogleFonts.inter(color: AppColors.text, fontWeight: FontWeight.bold),
        ),
        appBarTheme: AppBarTheme(
          backgroundColor: AppColors.bg,
          elevation: 0,
          titleTextStyle: GoogleFonts.inter(
            fontSize: 20, fontWeight: FontWeight.bold, color: AppColors.text,
          ),
          iconTheme: const IconThemeData(color: AppColors.text),
        ),
        bottomNavigationBarTheme: const BottomNavigationBarThemeData(
          backgroundColor: AppColors.card,
          selectedItemColor: AppColors.accent,
          unselectedItemColor: AppColors.subtext,
        ),
        useMaterial3: true,
      );
}
