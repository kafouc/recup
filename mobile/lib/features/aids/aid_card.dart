/// Carte d'une aide : nom, montant (ou « À vérifier »), explication et liens
/// vers les sites officiels. Utilisée par l'écran des résultats et par
/// l'onglet Opportunités.
library;

import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../l10n/generated/app_localizations.dart';
import 'aids_repository.dart';

/// Formate des centimes en euros, dans la langue du téléphone ("230,00 €").
NumberFormat euroFormat(BuildContext context) =>
    NumberFormat.simpleCurrency(locale: Localizations.localeOf(context).toString(), name: 'EUR');

class AidCard extends StatelessWidget {
  const AidCard({required this.aid, super.key});

  final Aid aid;

  Future<void> _open(BuildContext context, String url) async {
    final messenger = ScaffoldMessenger.of(context);
    final message = AppLocalizations.of(context).errorOpenLink;
    // Le lien s'ouvre dans le navigateur du téléphone, hors de l'app :
    // l'utilisateur voit bien qu'il est sur le site officiel.
    final opened = await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
    if (!opened) messenger.showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final euros = euroFormat(context);
    final amount = aid.monthlyCents;

    return Card(
      key: Key('aid-${aid.id}'),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(child: Text(aid.name, style: theme.textTheme.titleMedium)),
                const SizedBox(width: 8),
                if (amount != null)
                  Text(
                    l10n.aidPerMonth(euros.format(amount / 100)),
                    style: theme.textTheme.titleMedium?.copyWith(color: theme.colorScheme.primary),
                  )
                else
                  Chip(label: Text(l10n.aidToCheck), visualDensity: VisualDensity.compact),
              ],
            ),
            const SizedBox(height: 8),
            Text(aid.description),
            const SizedBox(height: 8),
            Text(aid.explanation, style: theme.textTheme.bodySmall),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              children: [
                TextButton(onPressed: () => _open(context, aid.infoUrl), child: Text(l10n.aidLearnMore)),
                FilledButton.tonal(
                  // Le thème rend les FilledButton pleine largeur ; dans un Wrap, la
                  // largeur disponible est infinie : on remet une taille minimale normale.
                  style: FilledButton.styleFrom(minimumSize: const Size(64, 40)),
                  onPressed: () => _open(context, aid.applyUrl),
                  child: Text(l10n.aidApply),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// La liste des aides d'une simulation, avec le rappel « estimation, pas une garantie ».
class AidList extends StatelessWidget {
  const AidList({required this.simulation, super.key});

  final AidSimulation simulation;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).toString();
    final date = DateFormat.yMMMMd(locale);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (simulation.aids.isEmpty) Text(l10n.resultsNone),
        for (final aid in simulation.aids) AidCard(aid: aid),
        const SizedBox(height: 16),
        Text(
          l10n.resultsDisclaimer(date.format(simulation.simulatedAt), date.format(simulation.rulesReviewedOn)),
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }
}
