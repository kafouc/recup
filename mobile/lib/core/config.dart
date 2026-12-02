/// Configuration de l'app, fixée au moment de la compilation.
///
/// On passe l'adresse de l'API avec `--dart-define` :
///
///     flutter run --dart-define=API_BASE_URL=https://api-staging.recup.app
///
/// Valeur par défaut : l'API locale (docker compose). Sur l'émulateur
/// Android, "localhost" désigne l'émulateur lui-même ; l'ordinateur hôte
/// s'appelle 10.0.2.2. Le simulateur iOS, lui, partage le réseau du Mac.
library;

import 'dart:io' show Platform;

class AppConfig {
  const AppConfig({required this.apiBaseUrl});

  final String apiBaseUrl;

  factory AppConfig.fromEnvironment() {
    const fromDefine = String.fromEnvironment('API_BASE_URL');
    if (fromDefine.isNotEmpty) return const AppConfig(apiBaseUrl: fromDefine);
    final host = Platform.isAndroid ? '10.0.2.2' : 'localhost';
    return AppConfig(apiBaseUrl: 'http://$host:8000');
  }
}
