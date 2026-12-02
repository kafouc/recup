/// Point d'entrée de l'app.
///
/// `ProviderScope` rend tous les providers Riverpod disponibles dans l'app.
/// Lancement en local (avec l'API de docker compose qui tourne) :
///
///     flutter run
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'app/app.dart';

void main() {
  runApp(const ProviderScope(child: RecupApp()));
}
