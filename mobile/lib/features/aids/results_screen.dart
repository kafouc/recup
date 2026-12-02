/// Écran affiché juste après le questionnaire :
/// « Tu as probablement droit à 3 aides — environ 690 € par mois ».
///
/// Le total ne compte que les aides au montant calculé ; celles marquées
/// « À vérifier » sont listées sans montant (on ne promet jamais un chiffre
/// qu'on ne peut pas justifier).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app/router.dart';
import '../../l10n/generated/app_localizations.dart';
import '../auth/error_messages.dart';
import 'aid_card.dart';
import 'aids_repository.dart';

class ResultsScreen extends ConsumerWidget {
  const ResultsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final latest = ref.watch(latestSimulationProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.resultsTitle), automaticallyImplyLeading: false),
      body: latest.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => _Retry(message: apiErrorMessage(l10n, error)),
        data: (simulation) => simulation == null
            ? _Retry(message: l10n.homeNoSimulation)
            : ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  ResultsSummary(simulation: simulation),
                  const SizedBox(height: 16),
                  AidList(simulation: simulation),
                  const SizedBox(height: 24),
                  FilledButton(
                    key: const Key('go-home-button'),
                    onPressed: () => context.go(Routes.home),
                    child: Text(l10n.goHome),
                  ),
                ],
              ),
      ),
    );
  }
}

/// Le résumé en haut : nombre d'aides, total par mois et par an.
class ResultsSummary extends StatelessWidget {
  const ResultsSummary({required this.simulation, super.key});

  final AidSimulation simulation;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final euros = euroFormat(context);
    final hasTotal = simulation.totalMonthlyCents > 0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(l10n.resultsCount(simulation.aids.length), style: theme.textTheme.headlineSmall),
        if (hasTotal) ...[
          const SizedBox(height: 8),
          Text(
            l10n.resultsMonthly(euros.format(simulation.totalMonthlyCents / 100)),
            key: const Key('results-monthly'),
            style: theme.textTheme.titleLarge?.copyWith(color: theme.colorScheme.primary),
          ),
          Text(l10n.resultsYearly(euros.format(simulation.totalYearlyCents / 100))),
        ],
      ],
    );
  }
}

class _Retry extends ConsumerWidget {
  const _Retry({required this.message});

  final String message;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(message, textAlign: TextAlign.center),
            const SizedBox(height: 16),
            FilledButton(onPressed: () => ref.invalidate(latestSimulationProvider), child: Text(l10n.retry)),
          ],
        ),
      ),
    );
  }
}
