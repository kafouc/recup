/// Onglet Suivi : chaque demande en cours, en 3 étapes
/// « Demande envoyée » -> « Réponse reçue » -> « Argent versé ».
/// Pour l'instant, les trains (étape 5) ; colis et vols suivront.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app/router.dart';
import '../../l10n/generated/app_localizations.dart';
import '../aids/aid_card.dart';
import '../auth/error_messages.dart';
import '../trains/trains_repository.dart';
import '../trains/trip_widgets.dart';

class CasesScreen extends ConsumerWidget {
  const CasesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final trains = ref.watch(trainsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.tabCases)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(trainsProvider.future),
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: switch (trains) {
            AsyncData(value: final data?) when data.claims.isNotEmpty => [
              for (final trip in data.claims) _ClaimCard(trip: trip),
            ],
            AsyncData() => [Text(l10n.casesEmpty, textAlign: TextAlign.center)],
            AsyncError(:final error) => [Text(apiErrorMessage(l10n, error), textAlign: TextAlign.center)],
            _ => [const Center(child: CircularProgressIndicator())],
          },
        ),
      ),
    );
  }
}

class _ClaimCard extends StatelessWidget {
  const _ClaimCard({required this.trip});

  final Trip trip;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final euros = euroFormat(context);
    final expected = trip.claim!.expectedCents;
    return Card(
      key: Key('case-${trip.id}'),
      child: InkWell(
        onTap: () => context.push(Routes.trip(trip.id)),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.train_outlined),
                  const SizedBox(width: 8),
                  Expanded(child: Text(tripTitle(l10n, trip), style: theme.textTheme.titleMedium)),
                  if (expected != null) Text(euros.format(expected / 100), style: theme.textTheme.titleMedium),
                ],
              ),
              ClaimProgress(claim: trip.claim!),
            ],
          ),
        ),
      ),
    );
  }
}
