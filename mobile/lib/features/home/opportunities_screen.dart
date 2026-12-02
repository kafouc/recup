/// Onglet Opportunités : une carte par aide détectée (dernière simulation).
/// Les remboursements (trains, colis, vols) s'y ajouteront aux étapes suivantes.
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
        // Tirer vers le bas recharge la dernière simulation.
        onRefresh: () => ref.refresh(latestSimulationProvider.future),
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: switch (latest) {
            AsyncData(value: final simulation?) => [
              ResultsSummary(simulation: simulation),
              const SizedBox(height: 16),
              AidList(simulation: simulation),
            ],
            AsyncData() => [Text(l10n.comingSoonOpportunities, textAlign: TextAlign.center)],
            AsyncError(:final error) => [Text(apiErrorMessage(l10n, error), textAlign: TextAlign.center)],
            _ => [const Center(child: CircularProgressIndicator())],
          },
        ),
      ),
    );
  }
}
