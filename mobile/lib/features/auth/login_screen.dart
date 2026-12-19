import 'package:flutter/material.dart';

import '../../core/theme.dart';

/// Écran de connexion (maquette). La logique JWT arrive au Sprint 1.
class LoginScreen extends StatelessWidget {
  const LoginScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: SafeLensColors.navy,
      body: SafeArea(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Padding(
              padding: EdgeInsets.fromLTRB(28, 48, 28, 32),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('SafeLens', style: TextStyle(color: Colors.white, fontSize: 34, fontWeight: FontWeight.w700)),
                  SizedBox(height: 8),
                  Text('Signalez un incident HSE en moins de 2 minutes.',
                      style: TextStyle(color: Color(0xFFC9D3E1), fontSize: 16)),
                ],
              ),
            ),
            Expanded(
              child: Container(
                padding: const EdgeInsets.all(28),
                decoration: const BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Text('Connexion', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 20),
                    const TextField(decoration: InputDecoration(labelText: 'E-mail professionnel')),
                    const SizedBox(height: 16),
                    const TextField(obscureText: true, decoration: InputDecoration(labelText: 'Mot de passe')),
                    const SizedBox(height: 20),
                    FilledButton(onPressed: () {}, child: const Text('Se connecter')),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
