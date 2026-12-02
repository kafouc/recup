/// Cadre commun aux 3 onglets : la barre de navigation du bas.
library;

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/generated/app_localizations.dart';

class HomeShell extends StatelessWidget {
  const HomeShell({required this.shell, super.key});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      body: shell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: shell.currentIndex,
        // Toucher l'onglet déjà ouvert le ramène à son écran de départ.
        onDestinationSelected: (index) => shell.goBranch(index, initialLocation: index == shell.currentIndex),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.savings_outlined), label: l10n.tabHome),
          NavigationDestination(icon: const Icon(Icons.lightbulb_outline), label: l10n.tabOpportunities),
          NavigationDestination(icon: const Icon(Icons.timeline), label: l10n.tabCases),
        ],
      ),
    );
  }
}
