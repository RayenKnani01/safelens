import 'package:flutter/material.dart';

import 'core/theme.dart';
import 'features/auth/login_screen.dart';

void main() => runApp(const SafeLensApp());

class SafeLensApp extends StatelessWidget {
  const SafeLensApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'SafeLens',
      debugShowCheckedModeBanner: false,
      theme: SafeLensTheme.light,
      home: const LoginScreen(),
    );
  }
}
