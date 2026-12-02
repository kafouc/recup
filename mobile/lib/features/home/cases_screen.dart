import 'package:material_ui/material_ui.dart';

import '../../l10n/generated/app_localizations.dart';

/// Onglet Suivi : « Demande envoyée » -> « Réponse reçue » -> « Argent versé » (étapes 5 à 7).
class CasesScreen extends StatelessWidget {
  const CasesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.tabCases)),
      body: Center(child: Text(l10n.comingSoonCases, textAlign: TextAlign.center)),
    );
  }
}
