/// Couleurs et styles de l'app.
///
/// Material 3 génère toute une palette (fonds, boutons, erreurs, mode
/// sombre...) à partir d'une seule couleur "graine". On choisit un vert :
/// l'argent, quelque chose de positif, sans le côté "banque" du bleu.
library;

import 'package:material_ui/material_ui.dart';

const _seed = Color(0xFF0F7B5F);

ThemeData buildTheme(Brightness brightness) {
  final scheme = ColorScheme.fromSeed(seedColor: _seed, brightness: brightness);
  return ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder()),
    filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(52))),
  );
}
