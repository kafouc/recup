/// Écran « Mes emails » (/emails).
///
/// 1. Sans accord : on explique ce qu'on lit, ce qu'on ne fait jamais, et la
///    phase de test (boîte Gmail). Bouton « J'accepte ».
/// 2. Avec accord : l'adresse de transfert (copier / changer), le mode
///    d'emploi, le code de confirmation Gmail s'il y en a un, la liste des
///    emails reçus (supprimables un par un), et « Arrêter le transfert ».
library;

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../app/router.dart';
import '../../core/auth/auth_controller.dart';
import '../../l10n/generated/app_localizations.dart';
import '../auth/error_messages.dart';
import 'extraction_summary.dart';
import 'fiche_form.dart';
import 'inbox_repository.dart';

class InboxScreen extends ConsumerWidget {
  const InboxScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final view = ref.watch(inboxViewProvider);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.inboxTitle)),
      body: switch (view) {
        AsyncData(value: InboxNeedsConsent()) => const _ConsentView(),
        AsyncData(value: InboxReady(:final inbox)) => _InboxView(inbox: inbox),
        AsyncError(:final error) => _ErrorView(message: apiErrorMessage(l10n, error)),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }
}

/// Lance une action, recharge l'écran, et affiche l'erreur éventuelle.
Future<bool> _run(BuildContext context, WidgetRef ref, Future<void> Function(InboxRepository) action) async {
  final l10n = AppLocalizations.of(context);
  final messenger = ScaffoldMessenger.of(context);
  try {
    await action(ref.read(inboxRepositoryProvider));
    ref.invalidate(inboxViewProvider);
    return true;
  } on Object catch (error) {
    messenger.showSnackBar(SnackBar(content: Text(apiErrorMessage(l10n, error))));
    return false;
  }
}

Future<bool> _confirm(BuildContext context, {required String message, required String action}) async {
  final l10n = AppLocalizations.of(context);
  final confirmed = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      content: Text(message),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context, false), child: Text(l10n.cancel)),
        TextButton(
          key: const Key('confirm-button'),
          onPressed: () => Navigator.pop(context, true),
          child: Text(action),
        ),
      ],
    ),
  );
  return confirmed ?? false;
}

class _ErrorView extends ConsumerWidget {
  const _ErrorView({required this.message});

  final String message;

  @override
  Widget build(BuildContext context, WidgetRef ref) => Center(
    child: Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(message, textAlign: TextAlign.center),
          const SizedBox(height: 16),
          FilledButton(
            onPressed: () => ref.invalidate(inboxViewProvider),
            child: Text(AppLocalizations.of(context).retry),
          ),
        ],
      ),
    ),
  );
}

class _ConsentView extends ConsumerStatefulWidget {
  const _ConsentView();

  @override
  ConsumerState<_ConsentView> createState() => _ConsentViewState();
}

class _ConsentViewState extends ConsumerState<_ConsentView> {
  bool _sending = false;

  Future<void> _accept() async {
    setState(() => _sending = true);
    final ok = await _run(context, ref, (repository) => repository.grantConsent());
    if (!ok && mounted) setState(() => _sending = false);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    Widget section(IconData icon, String title, String body) => Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: theme.colorScheme.primary),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: theme.textTheme.titleMedium),
                const SizedBox(height: 4),
                Text(body),
              ],
            ),
          ),
        ],
      ),
    );

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text(l10n.consentTitle, style: theme.textTheme.headlineSmall),
        const SizedBox(height: 8),
        Text(l10n.consentIntro),
        const SizedBox(height: 24),
        section(Icons.visibility_outlined, l10n.consentWeReadTitle, l10n.consentWeReadBody),
        section(Icons.block, l10n.consentNeverTitle, l10n.consentNeverBody),
        section(Icons.science_outlined, l10n.consentTestTitle, l10n.consentTestBody),
        section(Icons.delete_outline, l10n.consentStopTitle, l10n.consentStopBody),
        const SizedBox(height: 8),
        FilledButton(
          key: const Key('consent-accept'),
          onPressed: _sending ? null : _accept,
          child: Text(l10n.consentAccept),
        ),
        const SizedBox(height: 8),
        Text(l10n.consentVersion(consentTextVersion), style: theme.textTheme.bodySmall, textAlign: TextAlign.center),
      ],
    );
  }
}

class _InboxView extends ConsumerWidget {
  const _InboxView({required this.inbox});

  final Inbox inbox;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final code = inbox.latestConfirmationCode;
    final userEmail = ref.watch(authControllerProvider).value?.email ?? '';

    return RefreshIndicator(
      onRefresh: () => ref.refresh(inboxViewProvider.future),
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          _AddressCard(address: inbox.address),
          if (code != null) ...[
            const SizedBox(height: 12),
            Card(
              color: theme.colorScheme.secondaryContainer,
              child: ListTile(
                key: const Key('confirmation-code'),
                leading: const Icon(Icons.key),
                title: Text(l10n.inboxConfirmationCode(code)),
                subtitle: Text(l10n.inboxConfirmationCodeHelp),
                trailing: IconButton(
                  tooltip: l10n.copy,
                  icon: const Icon(Icons.copy),
                  onPressed: () => _copy(context, code, l10n.copied),
                ),
              ),
            ),
          ],
          const SizedBox(height: 12),
          Card(
            child: ExpansionTile(
              key: const Key('how-to'),
              title: Text(l10n.inboxHowTitle),
              childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
              expandedCrossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(l10n.inboxHowManualTitle, style: theme.textTheme.titleSmall),
                const SizedBox(height: 4),
                Text(l10n.inboxHowManualBody(userEmail)),
                const SizedBox(height: 12),
                Text(l10n.inboxHowAutoTitle, style: theme.textTheme.titleSmall),
                const SizedBox(height: 4),
                Text(l10n.inboxHowAutoBody),
              ],
            ),
          ),
          const SizedBox(height: 24),
          Text(l10n.inboxEmailsTitle, style: theme.textTheme.titleMedium),
          const SizedBox(height: 8),
          if (inbox.emails.isEmpty)
            Padding(padding: const EdgeInsets.symmetric(vertical: 16), child: Text(l10n.inboxEmpty))
          else
            for (final email in inbox.emails) _EmailTile(email: email),
          const SizedBox(height: 32),
          OutlinedButton.icon(
            key: const Key('stop-forwarding'),
            icon: const Icon(Icons.stop_circle_outlined),
            label: Text(l10n.inboxStop),
            onPressed: () async {
              final confirmed = await _confirm(context, message: l10n.inboxStopConfirm, action: l10n.inboxStopAction);
              if (confirmed && context.mounted) await _run(context, ref, (r) => r.revokeConsent());
            },
          ),
        ],
      ),
    );
  }
}

void _copy(BuildContext context, String text, String done) {
  final messenger = ScaffoldMessenger.of(context);
  Clipboard.setData(ClipboardData(text: text));
  messenger.showSnackBar(SnackBar(content: Text(done)));
}

class _AddressCard extends ConsumerWidget {
  const _AddressCard({required this.address});

  final String address;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(l10n.inboxAddressTitle, style: theme.textTheme.titleMedium),
            const SizedBox(height: 8),
            SelectableText(address, key: const Key('forwarding-address'), style: theme.textTheme.bodyLarge),
            const SizedBox(height: 4),
            Text(l10n.inboxAddressHelp, style: theme.textTheme.bodySmall),
            const SizedBox(height: 12),
            // Pas de Row avec deux boutons pleine largeur (le thème les
            // étire) : un bouton plein puis un bouton texte en dessous.
            FilledButton.icon(
              key: const Key('copy-address'),
              icon: const Icon(Icons.copy),
              label: Text(l10n.copy),
              onPressed: () => _copy(context, address, l10n.copied),
            ),
            TextButton(
              key: const Key('regenerate-address'),
              onPressed: () async {
                final confirmed = await _confirm(
                  context,
                  message: l10n.inboxRegenerateConfirm,
                  action: l10n.inboxRegenerateAction,
                );
                if (confirmed && context.mounted) await _run(context, ref, (r) => r.regenerateAddress());
              },
              child: Text(l10n.inboxRegenerate),
            ),
          ],
        ),
      ),
    );
  }
}

class _EmailTile extends ConsumerWidget {
  const _EmailTile({required this.email});

  final InboundEmail email;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).toLanguageTag();
    final date = DateFormat.yMMMd(locale).add_Hm().format(email.receivedAt);
    final title = email.isRefused
        ? _refusalLabel(l10n, email.rejectionReason)
        : (email.merchant ?? email.subject ?? '—');
    final details = [if (!email.isRefused) _kindLabel(l10n, email.kind), date].join(' · ');
    // Ce que l'IA a lu (étape 3). Toujours présenté comme « à vérifier » :
    // l'IA lit, elle ne décide rien, et elle peut se tromper.
    final extraction = email.isRefused ? null : email.extraction;
    final summary = extraction == null ? null : extractionSummary(l10n, locale, email.kind, extraction.fields);
    final lines = [if (!email.isRefused && email.subject != null) email.subject!, details];
    return Card(
      child: ListTile(
        key: Key('email-${email.id}'),
        leading: Icon(_kindIcon(email)),
        title: Text(title),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(lines.join('\n')),
            if (extraction != null) ...[
              const SizedBox(height: 6),
              if (summary != null)
                Text(
                  summary,
                  key: Key('extraction-${email.id}'),
                  style: Theme.of(context).textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600),
                ),
              if (extraction.confirmed)
                Text(
                  l10n.ficheConfirmedNote,
                  key: Key('confirmed-${email.id}'),
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(color: Theme.of(context).colorScheme.primary),
                )
              else if (extraction.isSuspect)
                Text(
                  l10n.extractionSuspicious,
                  key: Key('suspect-${email.id}'),
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(color: Theme.of(context).colorScheme.error),
                )
              else
                Text(
                  summary != null ? l10n.extractionAuto : l10n.extractionNothing,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
            ],
            // Vérifier (ou remplir) la fiche : seule une fiche vérifiée
            // servira à une démarche.
            if (!email.isRefused && ficheSpecs.containsKey(email.kind))
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton(
                  key: Key('review-${email.id}'),
                  style: TextButton.styleFrom(padding: EdgeInsets.zero, visualDensity: VisualDensity.compact),
                  onPressed: () => context.push(Routes.inboxFiche(email.id)),
                  child: Text(switch (extraction) {
                    EmailExtraction(confirmed: true) => l10n.ficheEdit,
                    EmailExtraction(isSuspect: false, fields: final fields?) when fields.isNotEmpty => l10n.ficheReview,
                    _ => l10n.ficheFill,
                  }),
                ),
              ),
          ],
        ),
        isThreeLine: lines.length > 1 || extraction != null,
        trailing: IconButton(
          key: Key('delete-${email.id}'),
          tooltip: l10n.delete,
          icon: const Icon(Icons.delete_outline),
          onPressed: () => _run(context, ref, (r) => r.deleteEmail(email.id)),
        ),
      ),
    );
  }
}

IconData _kindIcon(InboundEmail email) {
  if (email.isRefused) return Icons.gpp_bad_outlined;
  return switch (email.kind) {
    'train' => Icons.train,
    'vol' => Icons.flight,
    'commande' || 'retour' => Icons.shopping_bag_outlined,
    'livraison' => Icons.local_shipping_outlined,
    'remboursement' => Icons.euro,
    'perturbation' => Icons.schedule,
    'confirmation_transfert' => Icons.key,
    _ => Icons.mail_outline,
  };
}

String _kindLabel(AppLocalizations l10n, String? kind) => switch (kind) {
  'train' => l10n.kindTrain,
  'vol' => l10n.kindFlight,
  'commande' => l10n.kindOrder,
  'livraison' => l10n.kindDelivery,
  'remboursement' => l10n.kindRefund,
  'perturbation' => l10n.kindDisruption,
  'retour' => l10n.kindReturn,
  'confirmation_transfert' => l10n.kindForwardingConfirmation,
  _ => l10n.kindUnknown,
};

String _refusalLabel(AppLocalizations l10n, String? reason) => switch (reason) {
  'trop_volumineux' => l10n.refusedTooBig,
  _ => l10n.refusedSender,
};
