/// Écran « Vérifier la fiche » (/emails/fiche/:id).
///
/// L'IA lit, elle ne décide pas (ADR 0009) : ce qu'elle a lu dans un email
/// est montré ici, champ par champ, pour que l'utilisateur corrige ce qui est
/// faux et complète ce qui manque. **Seule une fiche validée ici servira à
/// une démarche.** Si rien n'a été lu (IA éteinte, email suspect), on peut
/// tout remplir à la main.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/generated/app_localizations.dart';
import '../auth/error_messages.dart';
import 'fiche_form.dart';
import 'fiche_labels.dart';
import 'inbox_repository.dart';

class FicheScreen extends ConsumerStatefulWidget {
  const FicheScreen({required this.emailId, super.key});

  final String emailId;

  @override
  ConsumerState<FicheScreen> createState() => _FicheScreenState();
}

class _FicheScreenState extends ConsumerState<FicheScreen> {
  final _formKey = GlobalKey<FormState>();
  FicheDraft? _draft;
  bool _sending = false;

  Future<void> _submit(FicheDraft draft) async {
    if (!_formKey.currentState!.validate()) return;
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _sending = true);
    try {
      await ref.read(inboxRepositoryProvider).confirmFiche(widget.emailId, draft.toJson());
      ref.invalidate(inboxViewProvider);
      messenger.showSnackBar(SnackBar(content: Text(l10n.ficheConfirmed)));
      if (mounted) context.pop();
    } on Object catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(apiErrorMessage(l10n, error))));
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final view = ref.watch(inboxViewProvider);
    final emails = switch (view) {
      AsyncData(value: InboxReady(:final inbox)) => inbox.emails,
      _ => null,
    };
    if (emails == null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.ficheTitle)),
        body: view.isLoading
            ? const Center(child: CircularProgressIndicator())
            : Center(child: Text(l10n.errorUnknown)),
      );
    }
    final email = emails.where((e) => e.id == widget.emailId).firstOrNull;
    final spec = ficheSpecs[email?.kind];
    if (email == null || spec == null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.ficheTitle)),
        body: Center(child: Text(l10n.ficheNotFound)),
      );
    }
    final locale = Localizations.localeOf(context).toLanguageTag();
    final extraction = email.extraction;
    // Le brouillon est créé une seule fois : un rechargement de la liste ne
    // doit pas effacer ce que l'utilisateur est en train de taper.
    final draft = _draft ??= FicheDraft.fromJson(
      spec,
      extraction?.isSuspect ?? false ? null : extraction?.fields,
      decimalSeparator: locale.startsWith('fr') ? ',' : '.',
    );
    final kind = email.kind!;
    final intro = switch (extraction) {
      EmailExtraction(confirmed: true) => l10n.ficheIntroConfirmed,
      EmailExtraction(isSuspect: true) => l10n.ficheIntroSuspect,
      EmailExtraction(fields: final fields?) when fields.isNotEmpty => l10n.ficheIntroRead,
      _ => l10n.ficheIntroEmpty,
    };
    final isFlight = kind == 'vol';

    return Scaffold(
      appBar: AppBar(title: Text(l10n.ficheTitle)),
      body: Form(
        key: _formKey,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
          children: [
            Text(email.merchant ?? email.subject ?? '', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Text(
              intro,
              style: extraction?.isSuspect ?? false
                  ? TextStyle(color: Theme.of(context).colorScheme.error)
                  : Theme.of(context).textTheme.bodyMedium,
            ),
            const SizedBox(height: 16),
            for (final field in spec.fields) _field(kind, field, draft.values, 'field-${field.key}', locale),
            if (spec.hasItems)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: TextFormField(
                  key: const Key('field-items'),
                  initialValue: draft.items,
                  minLines: 2,
                  maxLines: 6,
                  decoration: InputDecoration(labelText: l10n.fieldItems, helperText: l10n.ficheItemsHelp),
                  onChanged: (value) => draft.items = value,
                ),
              ),
            for (final (index, segment) in draft.segments.indexed)
              Column(
                key: ObjectKey(segment),
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          isFlight ? l10n.ficheSegmentFlight(index + 1) : l10n.ficheSegmentTrain(index + 1),
                          style: Theme.of(context).textTheme.titleSmall,
                        ),
                      ),
                      if (draft.segments.length > 1)
                        IconButton(
                          key: Key('remove-segment-$index'),
                          tooltip: l10n.ficheRemoveSegment,
                          icon: const Icon(Icons.remove_circle_outline),
                          onPressed: () => setState(() => draft.segments.removeAt(index)),
                        ),
                    ],
                  ),
                  for (final field in spec.segments) _field(kind, field, segment, 'field-$index-${field.key}', locale),
                ],
              ),
            if (spec.segments.isNotEmpty && draft.segments.length < FicheSpec.maxSegments)
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton.icon(
                  key: const Key('add-segment'),
                  icon: const Icon(Icons.add),
                  label: Text(isFlight ? l10n.ficheAddFlight : l10n.ficheAddTrain),
                  onPressed: () => setState(draft.addSegment),
                ),
              ),
            const SizedBox(height: 16),
            FilledButton(
              key: const Key('confirm-fiche'),
              onPressed: _sending ? null : () => _submit(draft),
              child: Text(l10n.ficheConfirmButton),
            ),
          ],
        ),
      ),
    );
  }

  Widget _field(String kind, FieldSpec field, Map<String, Object?> values, String key, String locale) {
    final l10n = AppLocalizations.of(context);
    final label = fieldLabel(l10n, kind, field.key);
    final Widget input = switch (field.type) {
      FieldType.text || FieldType.amount || FieldType.minutes => TextFormField(
        key: Key(key),
        initialValue: values[field.key] as String? ?? '',
        decoration: InputDecoration(labelText: label),
        keyboardType: field.type == FieldType.text
            ? TextInputType.text
            : const TextInputType.numberWithOptions(decimal: true),
        onChanged: (value) => values[field.key] = value,
        validator: (value) => switch (field.type) {
          FieldType.amount when parseAmount(value ?? '')?.isNaN ?? false => l10n.ficheInvalidAmount,
          FieldType.minutes when (value ?? '').trim().isNotEmpty && int.tryParse(value!.trim()) == null =>
            l10n.ficheInvalidMinutes,
          _ => null,
        },
      ),
      FieldType.date || FieldType.dateTime => _DateField(
        key: Key(key),
        label: label,
        value: values[field.key] as DateTime?,
        withTime: field.type == FieldType.dateTime,
        locale: locale,
        onChanged: (value) => setState(() => values[field.key] = value),
      ),
      FieldType.flag => SwitchListTile(
        key: Key(key),
        contentPadding: EdgeInsets.zero,
        title: Text(label),
        value: values[field.key] == true,
        onChanged: (value) => setState(() => values[field.key] = value),
      ),
      FieldType.choice => DropdownButtonFormField<String?>(
        key: Key(key),
        initialValue: values[field.key] as String?,
        decoration: InputDecoration(labelText: label),
        items: [
          const DropdownMenuItem<String?>(child: Text('—')),
          for (final choice in field.choices) DropdownMenuItem(value: choice, child: Text(choiceLabel(l10n, choice))),
        ],
        onChanged: (value) => setState(() => values[field.key] = value),
      ),
    };
    return Padding(padding: const EdgeInsets.only(bottom: 12), child: input);
  }
}

/// Une date (et éventuellement une heure), choisie au calendrier : pas de
/// format à taper, donc pas d'erreur de saisie possible.
class _DateField extends StatelessWidget {
  const _DateField({
    required this.label,
    required this.value,
    required this.withTime,
    required this.locale,
    required this.onChanged,
    super.key,
  });

  final String label;
  final DateTime? value;
  final bool withTime;
  final String locale;
  final ValueChanged<DateTime?> onChanged;

  Future<void> _pick(BuildContext context) async {
    final current = value ?? DateTime.now();
    final day = await showDatePicker(
      context: context,
      initialDate: current,
      firstDate: DateTime(current.year - 2),
      lastDate: DateTime(current.year + 2),
    );
    if (day == null || !context.mounted) return;
    if (!withTime) return onChanged(day);
    final time = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(current));
    onChanged(DateTime(day.year, day.month, day.day, time?.hour ?? 0, time?.minute ?? 0));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final format = withTime ? DateFormat.yMMMd(locale).add_Hm() : DateFormat.yMMMd(locale);
    return InkWell(
      onTap: () => _pick(context),
      child: InputDecorator(
        decoration: InputDecoration(
          labelText: label,
          suffixIcon: value == null
              ? const Icon(Icons.calendar_today_outlined)
              : IconButton(tooltip: l10n.ficheClear, icon: const Icon(Icons.clear), onPressed: () => onChanged(null)),
        ),
        child: Text(value == null ? '—' : format.format(value!)),
      ),
    );
  }
}
