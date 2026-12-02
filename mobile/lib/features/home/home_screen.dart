/// Onglet Accueil : un grand chiffre (« 1 240 € récupérables ») et le total
/// déjà récupéré. Les montants viendront de l'API à l'étape 2 ; pour
/// l'instant on affiche 0 €, au bon format pour la langue du téléphone.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/auth/auth_controller.dart';
import '../../l10n/generated/app_localizations.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    // Les montants circulent toujours en centimes (entiers) ; on ne les
    // convertit en euros qu'au moment de l'affichage.
    final euros = NumberFormat.simpleCurrency(locale: Localizations.localeOf(context).toString(), name: 'EUR');
    const recoverableCents = 0;
    const recoveredCents = 0;

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.appName),
        actions: [
          IconButton(
            tooltip: l10n.logout,
            icon: const Icon(Icons.logout),
            onPressed: () => ref.read(authControllerProvider.notifier).logout(),
          ),
        ],
      ),
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              euros.format(recoverableCents / 100),
              key: const Key('recoverable-amount'),
              style: theme.textTheme.displayLarge?.copyWith(color: theme.colorScheme.primary),
            ),
            Text(l10n.homeRecoverable, style: theme.textTheme.titleMedium),
            const SizedBox(height: 24),
            Text(l10n.homeAlreadyRecovered(euros.format(recoveredCents / 100))),
          ],
        ),
      ),
    );
  }
}
