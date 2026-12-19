import 'package:flutter/material.dart';

class SafeLensColors {
  static const navy = Color(0xFF12233D);
  static const orange = Color(0xFFC2410C);
  static const background = Color(0xFFF4F6F8);
  static const muted = Color(0xFF5B6675);
  static const critical = Color(0xFFB42318);
  static const warning = Color(0xFFA15C07);
  static const success = Color(0xFF067647);
}

class SafeLensTheme {
  static ThemeData get light => ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(seedColor: SafeLensColors.navy, primary: SafeLensColors.orange),
        scaffoldBackgroundColor: SafeLensColors.background,
        filledButtonTheme: FilledButtonThemeData(
          style: FilledButton.styleFrom(
            backgroundColor: SafeLensColors.orange,
            minimumSize: const Size.fromHeight(52),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
          ),
        ),
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: Colors.white,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
        ),
      );
}
