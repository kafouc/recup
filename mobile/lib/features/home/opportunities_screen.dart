/// Onglet Opportunités : une carte par aide détectée (dernière simulation),
/// puis les trains en retard (étape 5). En haut, l'entrée vers « Mes emails »
/// (étape 2) : une réservation ou un avis de retard vérifié y crée un trajet.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app/router.dart';
import '../../l10n/generated/app_localizations.dart';
import '../aids/aid_card.dart';
import '../aids/aids_repository.dart';
import '../aids/results_screen.dart';
import '../auth/error_messages.dart';
import '../trains/trains_repository.dart';
import '../trains/trip_widgets.dart';

class OpportunitiesScreen extends ConsumerWidget {
  const OpportunitiesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final latest = ref.watch(latestSimulationProvider);
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.tabOpportunities),
        actions: [
          IconButton(
            key: const Key('edit-profile-button'),
            tooltip: l10n.editProfile,
            icon: const Icon(Icons.edit_outlined),
            onPressed: () => context.go(Routes.onboarding),
          ),
        ],
      ),
      body: RefreshIndicator(
        // Tirer vers le bas recharge la dernière simulation et les trajets.
        onRefresh: () async {
          ref
            ..invalidate(latestSimulationProvider)
            ..invalidate(trainsProvider);
          await Future.wait([ref.read(latestSimulationProvider.future), ref.read(trainsProvider.future)]);
        },
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            const InboxEntryCard(),
            const SizedBox(height: 16),
            ...switch (latest) {
              AsyncData(value: final simulation?) => [
                ResultsSummary(simulation: simulation),
                const SizedBox(height: 16),
                AidList(simulation: simulation),
              ],
              AsyncData() => [Text(l10n.comingSoonOpportunities, textAlign: TextAlign.center)],
              AsyncError(:final error) => [Text(apiErrorMessage(l10n, error), textAlign: TextAlign.center)],
              _ => [const Center(child: CircularProgressIndicator())],
            },
            const SizedBox(height: 24),
            const TrainsSection(),
          ],
        ),
      ),
    );
  }
}

/// Carte d'entrée vers l'écran « Mes emails ».
class InboxEntryCard extends StatelessWidget {
  const InboxEntryCard({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Card(
      color: theme.colorScheme.primaryContainer,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.forward_to_inbox, color: theme.colorScheme.onPrimaryContainer),
                const SizedBox(width: 12),
                Expanded(child: Text(l10n.inboxEntryTitle, style: theme.textTheme.titleMedium)),
              ],
            ),
            const SizedBox(height: 8),
            Text(l10n.inboxEntryBody),
            const SizedBox(height: 12),
            FilledButton(
              key: const Key('open-inbox'),
              onPressed: () => context.push(Routes.inbox),
              child: Text(l10n.inboxEntryAction),
            ),
          ],
        ),
      ),
    );
  }
}
