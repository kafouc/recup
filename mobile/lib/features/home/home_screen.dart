/// Onglet Accueil : un grand chiffre, le total estimé des aides par mois
/// (issu de la dernière simulation), ce que les compagnies de train doivent
/// encore, et le total déjà récupéré (argent versé, déclaré par l'utilisateur).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app/router.dart';
import '../../core/auth/auth_controller.dart';
import '../../l10n/generated/app_localizations.dart';
import '../aids/aid_card.dart';
import '../aids/aids_repository.dart';
import '../trains/trains_repository.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    // Les montants circulent toujours en centimes (entiers) ; on ne les
    // convertit en euros qu'au moment de l'affichage.
    final euros = euroFormat(context);
    final simulation = ref.watch(latestSimulationProvider).value;
    final recoverableCents = simulation?.totalMonthlyCents ?? 0;
    final trains = ref.watch(trainsProvider).value;
    final recoveredCents = trains?.recoveredCents ?? 0;
    final trainsPendingCents = trains?.pendingCents ?? 0;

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
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                euros.format(recoverableCents / 100),
                key: const Key('recoverable-amount'),
                style: theme.textTheme.displayLarge?.copyWith(color: theme.colorScheme.primary),
              ),
              Text(l10n.homeRecoverable, style: theme.textTheme.titleMedium, textAlign: TextAlign.center),
              const SizedBox(height: 8),
              if (simulation != null)
                TextButton(onPressed: () => context.go(Routes.opportunities), child: Text(l10n.homeSeeDetails)),
              if (trainsPendingCents > 0) ...[
                const SizedBox(height: 16),
                TextButton.icon(
                  key: const Key('home-trains-pending'),
                  icon: const Icon(Icons.train_outlined),
                  label: Text(l10n.homeTrainsPending(euros.format(trainsPendingCents / 100))),
                  onPressed: () => context.go(Routes.opportunities),
                ),
              ],
              const SizedBox(height: 24),
              Text(l10n.homeAlreadyRecovered(euros.format(recoveredCents / 100)), key: const Key('recovered-amount')),
            ],
          ),
        ),
      ),
    );
  }
}
