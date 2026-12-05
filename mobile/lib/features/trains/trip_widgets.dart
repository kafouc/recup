/// Morceaux d'écran partagés : la carte d'un trajet, la section « Trains »
/// de l'onglet Opportunités, les 3 étapes d'une demande.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../app/router.dart';
import '../../l10n/generated/app_localizations.dart';
import '../aids/aid_card.dart';
import '../auth/error_messages.dart';
import 'trains_repository.dart';

/// « Paris → Lyon », ou le train s'il n'y a pas de gares.
String tripTitle(AppLocalizations l10n, Trip trip) {
  if (trip.origin != null || trip.destination != null) {
    return '${trip.origin ?? '?'} → ${trip.destination ?? '?'}';
  }
  return trip.trainLabel.isEmpty ? l10n.trainUnnamed : trip.trainLabel;
}

/// Texte court de l'état d'un trajet, pour la liste.
String tripStatusLabel(AppLocalizations l10n, Trip trip, NumberFormat euros) {
  final claim = trip.claim;
  if (claim != null) return claimStatusLabel(l10n, claim.status);
  final c = trip.compensation;
  String amount() => c.amountCents == null ? '' : euros.format(c.amountCents! / 100);
  return switch (c.status) {
    'a_reclamer' => l10n.trainStatusToClaim(amount()),
    'automatique' => l10n.trainStatusAutomatic(amount()),
    'pas_de_droit' => l10n.trainStatusNothing,
    'a_completer' => l10n.trainStatusIncomplete,
    'a_verifier' => trip.cancelled ? l10n.trainStatusCancelled : l10n.trainStatusToCheck,
    'delai_depasse' => l10n.trainStatusTooLate,
    _ => '',
  };
}

String claimStatusLabel(AppLocalizations l10n, String status) => switch (status) {
  'envoyee' => l10n.claimSent,
  'reponse_recue' => l10n.claimAnswered,
  'argent_verse' => l10n.claimPaid,
  'refusee' => l10n.claimRefused,
  _ => status,
};

class TripTile extends StatelessWidget {
  const TripTile({required this.trip, super.key});

  final Trip trip;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final euros = euroFormat(context);
    final locale = Localizations.localeOf(context).toString();
    final day = trip.travelDate == null ? l10n.trainNoDate : DateFormat.yMMMd(locale).format(trip.travelDate!);
    final highlight = trip.pendingCents > 0 || trip.claim?.status == 'argent_verse';
    return Card(
      key: Key('trip-${trip.id}'),
      child: ListTile(
        leading: const Icon(Icons.train_outlined),
        title: Text(tripTitle(l10n, trip)),
        subtitle: Text([day, if (trip.trainLabel.isNotEmpty) trip.trainLabel].join(' · ')),
        trailing: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 140),
          child: Text(
            tripStatusLabel(l10n, trip, euros),
            textAlign: TextAlign.end,
            style: theme.textTheme.bodyMedium?.copyWith(
              color: highlight ? theme.colorScheme.primary : null,
              fontWeight: highlight ? FontWeight.bold : null,
            ),
          ),
        ),
        onTap: () => context.push(Routes.trip(trip.id)),
      ),
    );
  }
}

/// Section « Trains en retard » de l'onglet Opportunités.
class TrainsSection extends ConsumerWidget {
  const TrainsSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final euros = euroFormat(context);
    final trains = ref.watch(trainsProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(child: Text(l10n.trainsTitle, style: theme.textTheme.titleLarge)),
            TextButton.icon(
              key: const Key('add-trip'),
              icon: const Icon(Icons.add),
              label: Text(l10n.trainAdd),
              onPressed: () => context.push(Routes.tripNew),
            ),
          ],
        ),
        ...switch (trains) {
          AsyncData(value: final data?) when data.trips.isNotEmpty => [
            if (data.pendingCents > 0)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Text(
                  l10n.trainsPending(euros.format(data.pendingCents / 100)),
                  key: const Key('trains-pending'),
                  style: theme.textTheme.titleMedium?.copyWith(color: theme.colorScheme.primary),
                ),
              ),
            for (final trip in data.trips) TripTile(trip: trip),
          ],
          AsyncData() => [Text(l10n.trainsEmpty)],
          AsyncError(:final error) => [Text(apiErrorMessage(l10n, error))],
          _ => [const Center(child: CircularProgressIndicator())],
        },
      ],
    );
  }
}

/// Les 3 étapes d'une demande : envoyée, réponse reçue, argent versé.
class ClaimProgress extends StatelessWidget {
  const ClaimProgress({required this.claim, super.key});

  final TrainClaim claim;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final euros = euroFormat(context);
    final locale = Localizations.localeOf(context).toString();
    final date = DateFormat.yMMMd(locale);
    final refused = claim.status == 'refusee';
    final steps = [
      // OUIGO paie sans demande : pas d'étape « envoyée » dans ce cas.
      if (claim.sentAt != null || claim.status != 'argent_verse') (l10n.claimSent, claim.sentAt, true),
      (
        refused ? l10n.claimRefused : l10n.claimAnswered,
        claim.answeredAt,
        const {'reponse_recue', 'argent_verse', 'refusee'}.contains(claim.status),
      ),
      if (!refused)
        (
          claim.receivedCents == null ? l10n.claimPaid : l10n.claimPaidAmount(euros.format(claim.receivedCents! / 100)),
          claim.paidAt,
          claim.status == 'argent_verse',
        ),
    ];
    return Column(
      key: const Key('claim-progress'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final (label, at, done) in steps)
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            leading: Icon(
              done
                  ? (refused && label == l10n.claimRefused ? Icons.cancel : Icons.check_circle)
                  : Icons.circle_outlined,
              color: done ? (refused ? theme.colorScheme.error : theme.colorScheme.primary) : theme.disabledColor,
            ),
            title: Text(label),
            subtitle: at == null ? null : Text(date.format(at.toLocal())),
          ),
      ],
    );
  }
}
