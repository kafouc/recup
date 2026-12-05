/// Ajouter un trajet à la main (/trains/nouveau) ou compléter un trajet
/// existant (/trains/:id/modifier) : type de train, retard, prix payé...
///
/// En modification, seuls les champs changés sont envoyés : un prix lu sur
/// la réservation reste « lu sur la réservation » si on n'y touche pas.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app/router.dart';
import '../../core/widgets/date_field.dart';
import '../../l10n/generated/app_localizations.dart';
import '../auth/error_messages.dart';
import '../inbox/fiche_form.dart';
import 'trains_repository.dart';

/// Marques proposées dans la liste (l'ordre suit la fréquence probable).
const knownCarriers = ['TGV INOUI', 'OUIGO', 'Intercités', 'TER', 'TGV Lyria', 'Eurostar'];

class TripFormScreen extends ConsumerStatefulWidget {
  const TripFormScreen({this.tripId, super.key});

  /// null : nouveau trajet.
  final String? tripId;

  @override
  ConsumerState<TripFormScreen> createState() => _TripFormScreenState();
}

class _TripFormScreenState extends ConsumerState<TripFormScreen> {
  final _formKey = GlobalKey<FormState>();
  Map<String, Object?>? _initial;
  late Map<String, Object?> _values;
  bool _sending = false;

  /// Valeurs du formulaire, au format de l'API (montants en centimes).
  Map<String, Object?> _fromTrip(Trip? trip) => {
    'carrier': trip?.carrier,
    'train_number': trip?.trainNumber,
    'origin': trip?.origin,
    'destination': trip?.destination,
    'departure': trip?.departure,
    'booking_reference': trip?.bookingReference,
    'price_cents': trip?.priceCents,
    'delay_minutes': trip?.delayMinutes,
    'cancelled': trip?.cancelled ?? false,
  };

  String? _text(String key) {
    final value = (_values[key] as String?)?.trim();
    return value == null || value.isEmpty ? null : value;
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final router = GoRouter.of(context);
    final values = {
      for (final key in ['carrier', 'train_number', 'origin', 'destination', 'booking_reference']) key: _text(key),
      'departure': _values['departure'],
      'price_cents': _values['price_cents'],
      'delay_minutes': _values['delay_minutes'],
      'cancelled': _values['cancelled'],
    };
    // En modification : seulement ce qui a changé.
    final changed = {
      for (final entry in values.entries)
        if (widget.tripId == null || entry.value != _initial![entry.key])
          entry.key: entry.value is DateTime ? localIso(entry.value! as DateTime) : entry.value,
    };
    setState(() => _sending = true);
    try {
      final repository = ref.read(trainsRepositoryProvider);
      if (widget.tripId == null) {
        final trip = await repository.create(changed);
        ref.invalidate(trainsProvider);
        router.pushReplacement(Routes.trip(trip.id));
      } else {
        if (changed.isNotEmpty) await repository.update(widget.tripId!, changed);
        ref.invalidate(trainsProvider);
        messenger.showSnackBar(SnackBar(content: Text(l10n.trainSaved)));
        router.pop();
      }
    } on Object catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(apiErrorMessage(l10n, error))));
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final title = widget.tripId == null ? l10n.trainNewTitle : l10n.trainEditTitle;
    Trip? trip;
    if (widget.tripId != null) {
      final trains = ref.watch(trainsProvider);
      trip = trains.value?.trips.where((t) => t.id == widget.tripId).firstOrNull;
      if (trip == null) {
        return Scaffold(
          appBar: AppBar(title: Text(title)),
          body: Center(child: trains.isLoading ? const CircularProgressIndicator() : Text(l10n.trainNotFound)),
        );
      }
    }
    // Créées une seule fois : un rechargement ne doit pas effacer la saisie.
    if (_initial == null) {
      _initial = _fromTrip(trip);
      _values = Map.of(_initial!);
    }
    final locale = Localizations.localeOf(context).toLanguageTag();
    final separator = locale.startsWith('fr') ? ',' : '.';
    final carrier = _values['carrier'] as String?;
    final carriers = [...knownCarriers, if (carrier != null && !knownCarriers.contains(carrier)) carrier];
    final missing = trip?.compensation.missing ?? const <String>[];

    Widget text(String key, String label, {String? helper, TextInputType? keyboard}) => Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: TextFormField(
        key: Key('trip-$key'),
        initialValue: _values[key] as String? ?? '',
        keyboardType: keyboard,
        decoration: InputDecoration(labelText: label, helperText: helper, helperMaxLines: 3),
        onChanged: (value) => _values[key] = value,
      ),
    );

    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: Form(
        key: _formKey,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
          children: [
            if (widget.tripId == null) ...[Text(l10n.trainNewIntro), const SizedBox(height: 16)],
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: DropdownButtonFormField<String?>(
                key: const Key('trip-carrier'),
                initialValue: carrier,
                decoration: InputDecoration(
                  labelText: l10n.trainCarrier,
                  helperText: l10n.trainCarrierHelp,
                  helperMaxLines: 3,
                  errorText: missing.contains('carrier') && carrier == null ? l10n.trainMissingCarrier : null,
                ),
                items: [
                  const DropdownMenuItem<String?>(child: Text('—')),
                  for (final name in carriers) DropdownMenuItem(value: name, child: Text(name)),
                ],
                onChanged: (value) => setState(() => _values['carrier'] = value),
              ),
            ),
            text('train_number', l10n.trainNumber, keyboard: TextInputType.number),
            text('origin', l10n.trainOrigin),
            text('destination', l10n.trainDestination),
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: FormField<DateTime>(
                initialValue: _values['departure'] as DateTime?,
                validator: (_) =>
                    widget.tripId == null && _values['departure'] == null ? l10n.trainDepartureRequired : null,
                builder: (field) => Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    DateField(
                      key: const Key('trip-departure'),
                      label: l10n.trainDeparture,
                      value: _values['departure'] as DateTime?,
                      withTime: true,
                      locale: locale,
                      onChanged: (value) => setState(() {
                        _values['departure'] = value;
                        field.didChange(value);
                      }),
                    ),
                    if (field.hasError)
                      Padding(
                        padding: const EdgeInsets.only(top: 4, left: 12),
                        child: Text(
                          field.errorText!,
                          style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 12),
                        ),
                      ),
                  ],
                ),
              ),
            ),
            text('booking_reference', l10n.trainBookingReference, helper: l10n.trainBookingReferenceHelp),
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: TextFormField(
                key: const Key('trip-delay'),
                initialValue: (_values['delay_minutes'] as int?)?.toString() ?? '',
                keyboardType: TextInputType.number,
                decoration: InputDecoration(
                  labelText: l10n.trainDelay,
                  helperText: l10n.trainDelayHelp,
                  helperMaxLines: 4,
                ),
                validator: (value) {
                  final text = (value ?? '').trim();
                  if (text.isEmpty) return null;
                  final minutes = int.tryParse(text);
                  return minutes == null || minutes < 0 ? l10n.ficheInvalidMinutes : null;
                },
                onChanged: (value) => _values['delay_minutes'] = int.tryParse(value.trim()),
              ),
            ),
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: TextFormField(
                key: const Key('trip-price'),
                initialValue: _values['price_cents'] == null
                    ? ''
                    : ((_values['price_cents']! as int) / 100).toStringAsFixed(2).replaceAll('.', separator),
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                decoration: InputDecoration(
                  labelText: l10n.trainPrice,
                  helperText: l10n.trainPriceHelp,
                  helperMaxLines: 4,
                ),
                validator: (value) => parseAmount(value ?? '')?.isNaN ?? false ? l10n.ficheInvalidAmount : null,
                onChanged: (value) {
                  final amount = parseAmount(value);
                  _values['price_cents'] = amount == null || amount.isNaN ? null : (amount * 100).round();
                },
              ),
            ),
            SwitchListTile(
              key: const Key('trip-cancelled'),
              contentPadding: EdgeInsets.zero,
              title: Text(l10n.trainCancelled),
              value: _values['cancelled'] == true,
              onChanged: (value) => setState(() => _values['cancelled'] = value),
            ),
            const SizedBox(height: 16),
            FilledButton(key: const Key('save-trip'), onPressed: _sending ? null : _submit, child: Text(l10n.save)),
          ],
        ),
      ),
    );
  }
}
