/// Écran d'un trajet (/trains/:id) : ce que la compagnie doit, le dossier
/// prêt à recopier, et le suivi de la demande.
///
/// **C'est l'utilisateur qui dépose la demande** sur le site de la compagnie
/// (docs/plan-v1.md, étape 5) : l'app prépare tout et suit, elle n'envoie
/// rien à sa place.
library;

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../app/router.dart';
import '../../l10n/generated/app_localizations.dart';
import '../aids/aid_card.dart';
import '../auth/error_messages.dart';
import '../inbox/fiche_form.dart';
import 'trains_repository.dart';
import 'trip_widgets.dart';

class TripScreen extends ConsumerStatefulWidget {
  const TripScreen({required this.tripId, super.key});

  final String tripId;

  @override
  ConsumerState<TripScreen> createState() => _TripScreenState();
}

class _TripScreenState extends ConsumerState<TripScreen> {
  bool _busy = false;

  /// Lance une action sur le serveur, recharge la liste, affiche l'erreur s'il y en a une.
  Future<bool> _run(Future<void> Function(TrainsRepository repository) action) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      await action(ref.read(trainsRepositoryProvider));
      ref.invalidate(trainsProvider);
      return true;
    } on Object catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(apiErrorMessage(l10n, error))));
      return false;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _open(String url) async {
    final messenger = ScaffoldMessenger.of(context);
    final message = AppLocalizations.of(context).errorOpenLink;
    final opened = await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
    if (!opened) messenger.showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _delete() async {
    final l10n = AppLocalizations.of(context);
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.trainDeleteTitle),
        content: Text(l10n.trainDeleteBody),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: Text(l10n.cancel)),
          TextButton(
            key: const Key('confirm-button'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(l10n.delete),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    if (await _run((r) => r.delete(widget.tripId)) && mounted) context.pop();
  }

  /// Demande le montant reçu (prérempli avec le montant attendu).
  Future<int?> _askReceived(int? expectedCents) => showDialog<int>(
    context: context,
    builder: (_) => _ReceivedDialog(expectedCents: expectedCents),
  );

  Future<void> _paid(Trip trip) async {
    final cents = await _askReceived(trip.claim?.expectedCents ?? trip.compensation.amountCents);
    if (cents == null) return;
    await _run((r) => r.setClaim(trip.id, 'argent_verse', receivedCents: cents));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final trains = ref.watch(trainsProvider);
    final trip = trains.value?.trips.where((t) => t.id == widget.tripId).firstOrNull;
    if (trip == null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.trainTitle)),
        body: Center(child: trains.isLoading ? const CircularProgressIndicator() : Text(l10n.trainNotFound)),
      );
    }
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).toString();
    final c = trip.compensation;
    final when = trip.departure == null ? null : DateFormat.yMMMMEEEEd(locale).add_Hm().format(trip.departure!);
    final showDossier = c.status == 'a_reclamer' || trip.claim != null;

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.trainTitle),
        actions: [
          IconButton(
            key: const Key('delete-trip'),
            tooltip: l10n.delete,
            icon: const Icon(Icons.delete_outline),
            onPressed: _busy ? null : _delete,
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
        children: [
          Text(tripTitle(l10n, trip), style: theme.textTheme.titleLarge),
          if (trip.trainLabel.isNotEmpty || when != null)
            Text([trip.trainLabel, ?when].where((s) => s.isNotEmpty).join(' · ')),
          const SizedBox(height: 16),
          _CompensationCard(trip: trip),
          const SizedBox(height: 8),
          Align(
            alignment: Alignment.centerLeft,
            child: c.missing.isNotEmpty
                ? FilledButton.tonal(
                    key: const Key('edit-trip'),
                    style: FilledButton.styleFrom(minimumSize: const Size(64, 40)),
                    onPressed: () => context.push(Routes.tripEdit(trip.id)),
                    child: Text(l10n.trainComplete),
                  )
                : TextButton(
                    key: const Key('edit-trip'),
                    onPressed: () => context.push(Routes.tripEdit(trip.id)),
                    child: Text(l10n.trainEdit),
                  ),
          ),
          if (showDossier) ...[const SizedBox(height: 16), _Dossier(trip: trip, onOpen: _open)],
          if (c.status == 'automatique' || c.status == 'a_verifier' || c.status == 'pas_de_droit')
            if (c.infoUrl != null)
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton(onPressed: () => _open(c.infoUrl!), child: Text(l10n.trainRulesLink)),
              ),
          const SizedBox(height: 16),
          Text(l10n.claimTitle, style: theme.textTheme.titleMedium),
          const SizedBox(height: 8),
          ..._claimSection(l10n, trip),
          const SizedBox(height: 24),
          Text(
            l10n.trainDisclaimer(DateFormat.yMMMMd(locale).format(trains.value!.rulesReviewedOn)),
            style: theme.textTheme.bodySmall,
          ),
        ],
      ),
    );
  }

  List<Widget> _claimSection(AppLocalizations l10n, Trip trip) {
    final claim = trip.claim;
    final status = trip.compensation.status;
    Widget button(String key, String label, VoidCallback onPressed, {bool primary = false}) => Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: primary
          ? FilledButton(key: Key(key), onPressed: _busy ? null : onPressed, child: Text(label))
          : OutlinedButton(key: Key(key), onPressed: _busy ? null : onPressed, child: Text(label)),
    );

    if (claim == null) {
      return switch (status) {
        'a_reclamer' => [
          Text(l10n.claimNotYet),
          const SizedBox(height: 8),
          button('claim-sent', l10n.claimMarkSent, () => _run((r) => r.setClaim(trip.id, 'envoyee')), primary: true),
        ],
        'automatique' => [
          Text(l10n.claimAutomatic),
          const SizedBox(height: 8),
          button('claim-paid', l10n.claimMarkPaid, () => _paid(trip)),
        ],
        _ => [Text(l10n.claimNothingToDo)],
      };
    }
    return [
      ClaimProgress(claim: claim),
      if (claim.status == 'envoyee')
        button('claim-answered', l10n.claimMarkAnswered, () => _run((r) => r.setClaim(trip.id, 'reponse_recue'))),
      if (claim.status == 'envoyee' || claim.status == 'reponse_recue') ...[
        button('claim-paid', l10n.claimMarkPaid, () => _paid(trip), primary: true),
        button('claim-refused', l10n.claimMarkRefused, () => _run((r) => r.setClaim(trip.id, 'refusee'))),
      ],
      if (claim.status == 'refusee') Text(l10n.claimRefusedHelp),
      Align(
        alignment: Alignment.centerLeft,
        child: TextButton(
          key: const Key('claim-clear'),
          onPressed: _busy ? null : () => _run((r) => r.clearClaim(trip.id)),
          child: Text(l10n.claimClear),
        ),
      ),
    ];
  }
}

/// Ce que dit la règle, en clair.
class _CompensationCard extends StatelessWidget {
  const _CompensationCard({required this.trip});

  final Trip trip;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final euros = euroFormat(context);
    final locale = Localizations.localeOf(context).toString();
    final c = trip.compensation;
    String money(int cents) => euros.format(cents / 100);
    final scheme = schemeName(l10n, c.scheme);

    final (String title, List<String> lines) = switch (c.status) {
      'a_reclamer' || 'automatique' => (
        c.status == 'automatique'
            ? l10n.trainExpected(money(c.amountCents!))
            : l10n.trainToClaim(money(c.amountCents!)),
        [
          l10n.trainPercentOfPrice(c.percent!, money(trip.priceCents!), scheme),
          if (c.status == 'automatique') l10n.trainOuigoAutomatic,
          if (c.payment == 'bon') l10n.trainPaymentVoucher,
          if (c.payment == 'au_choix') l10n.trainPaymentChoice,
          if (c.deadline != null) l10n.trainDeadline(DateFormat.yMMMMd(locale).format(c.deadline!)),
          if (c.belowMinimum) l10n.trainBelowMinimum,
          if (c.scheme == 'europe') l10n.trainEuropeExceptions,
        ],
      ),
      'pas_de_droit' => (l10n.trainNothingTitle, [l10n.trainNothingBody(c.nextBandMinutes ?? 0, scheme)]),
      'a_completer' => (
        l10n.trainIncompleteTitle,
        [
          l10n.trainMissing(c.missing.map((m) => missingLabel(l10n, m)).join(', ')),
          if (c.percent != null) l10n.trainPercentKnown(c.percent!, scheme),
        ],
      ),
      'delai_depasse' => (
        l10n.trainTooLateTitle,
        [if (c.deadline != null) l10n.trainTooLateBody(DateFormat.yMMMMd(locale).format(c.deadline!))],
      ),
      _ => (
        trip.cancelled ? l10n.trainCancelledTitle : l10n.trainToCheckTitle,
        [trip.cancelled ? l10n.trainCancelledBody : l10n.trainTerBody],
      ),
    };
    final hasAmount = c.amountCents != null && const {'a_reclamer', 'automatique'}.contains(c.status);
    return Card(
      key: const Key('compensation'),
      color: hasAmount ? theme.colorScheme.primaryContainer : null,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title, style: theme.textTheme.titleMedium),
            for (final line in lines) Padding(padding: const EdgeInsets.only(top: 6), child: Text(line)),
            if (trip.delayMinutes != null) ...[
              const SizedBox(height: 6),
              Text(
                trip.delaySource == 'avis_transporteur'
                    ? l10n.trainDelayFromNotice(trip.delayMinutes!)
                    : l10n.trainDelayDeclared(trip.delayMinutes!),
                style: theme.textTheme.bodySmall,
              ),
            ],
          ],
        ),
      ),
    );
  }
}

String schemeName(AppLocalizations l10n, String scheme) => switch (scheme) {
  'g30' => l10n.schemeG30,
  'ouigo' => l10n.schemeOuigo,
  'europe' => l10n.schemeEurope,
  'ter' => l10n.schemeTer,
  _ => '',
};

String missingLabel(AppLocalizations l10n, String missing) => switch (missing) {
  'carrier' => l10n.trainMissingCarrier,
  'delay' => l10n.trainMissingDelay,
  'price' => l10n.trainMissingPrice,
  _ => missing,
};

/// Le dossier pré-rempli : chaque valeur à recopier dans le formulaire de la
/// compagnie, avec un bouton « copier ».
class _Dossier extends StatelessWidget {
  const _Dossier({required this.trip, required this.onOpen});

  final Trip trip;
  final Future<void> Function(String url) onOpen;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final euros = euroFormat(context);
    final locale = Localizations.localeOf(context).toString();
    final day = DateFormat.yMd(locale);
    final time = DateFormat.Hm(locale);
    final c = trip.compensation;
    final rows = <(String, String, String?)>[
      ('reference', l10n.dossierReference, trip.bookingReference),
      ('date', l10n.dossierDate, trip.travelDate == null ? null : day.format(trip.travelDate!)),
      ('train', l10n.dossierTrain, trip.trainLabel.isEmpty ? null : trip.trainLabel),
      ('route', l10n.dossierRoute, trip.origin == null && trip.destination == null ? null : tripTitle(l10n, trip)),
      ('departure', l10n.dossierDeparture, trip.departure == null ? null : time.format(trip.departure!)),
      ('arrival', l10n.dossierArrival, trip.arrival == null ? null : time.format(trip.arrival!)),
      ('delay', l10n.dossierDelay, trip.delayMinutes == null ? null : l10n.trainMinutes(trip.delayMinutes!)),
      ('price', l10n.dossierPrice, trip.priceCents == null ? null : euros.format(trip.priceCents! / 100)),
      ('amount', l10n.dossierAmount, c.amountCents == null ? null : euros.format(c.amountCents! / 100)),
    ];
    return Card(
      key: const Key('dossier'),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(l10n.dossierTitle, style: theme.textTheme.titleMedium),
            const SizedBox(height: 4),
            Text(l10n.dossierIntro, style: theme.textTheme.bodySmall),
            for (final (key, label, value) in rows)
              if (value != null)
                ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  title: Text(label, style: theme.textTheme.bodySmall),
                  subtitle: Text(value, style: theme.textTheme.bodyLarge),
                  trailing: IconButton(
                    key: Key('copy-$key'),
                    tooltip: l10n.copy,
                    icon: const Icon(Icons.copy),
                    onPressed: () async {
                      final messenger = ScaffoldMessenger.of(context);
                      await Clipboard.setData(ClipboardData(text: value));
                      messenger.showSnackBar(SnackBar(content: Text(l10n.dossierCopied(label))));
                    },
                  ),
                ),
            if (trip.bookingReference == null) Text(l10n.dossierNoReference, style: theme.textTheme.bodySmall),
            if (c.infoUrl != null) ...[
              const SizedBox(height: 8),
              FilledButton.icon(
                key: const Key('open-claim-form'),
                icon: const Icon(Icons.open_in_new),
                label: Text(l10n.dossierOpenForm),
                onPressed: () => onOpen(c.infoUrl!),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

/// Fenêtre « Argent reçu ». Elle garde son propre champ de saisie : il vit
/// aussi longtemps que la fenêtre, animation de fermeture comprise.
class _ReceivedDialog extends StatefulWidget {
  const _ReceivedDialog({required this.expectedCents});

  final int? expectedCents;

  @override
  State<_ReceivedDialog> createState() => _ReceivedDialogState();
}

class _ReceivedDialogState extends State<_ReceivedDialog> {
  final _formKey = GlobalKey<FormState>();
  final _controller = TextEditingController();

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final expected = widget.expectedCents;
    if (_controller.text.isEmpty && expected != null) {
      final french = Localizations.localeOf(context).languageCode == 'fr';
      _controller.text = (expected / 100).toStringAsFixed(2).replaceAll('.', french ? ',' : '.');
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l10n.claimReceivedTitle),
      content: Form(
        key: _formKey,
        child: TextFormField(
          key: const Key('received-amount'),
          controller: _controller,
          autofocus: true,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          decoration: InputDecoration(labelText: l10n.claimReceivedLabel),
          validator: (value) {
            final amount = parseAmount(value ?? '');
            return amount == null || amount.isNaN || amount <= 0 ? l10n.ficheInvalidAmount : null;
          },
        ),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: Text(l10n.cancel)),
        TextButton(
          key: const Key('confirm-received'),
          onPressed: () {
            if (!_formKey.currentState!.validate()) return;
            Navigator.pop(context, (parseAmount(_controller.text)! * 100).round());
          },
          child: Text(l10n.save),
        ),
      ],
    );
  }
}
