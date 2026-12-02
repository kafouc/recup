/// Résumé en une ligne de ce que l'IA a lu dans un email.
///
/// Fonction pure (sans widget) : facile à tester. Les noms de champs sont
/// ceux des fiches du serveur (backend/src/recup/extraction/schemas.py).
library;

import 'package:intl/intl.dart';

import '../../l10n/generated/app_localizations.dart';

String? extractionSummary(AppLocalizations l10n, String locale, String? kind, Map<String, dynamic>? fields) {
  if (fields == null) return null;
  String? text(String key, [Map<String, dynamic>? from]) {
    final value = (from ?? fields)[key];
    return value is String && value.isNotEmpty ? value : null;
  }

  String? day(String key, [Map<String, dynamic>? from]) {
    final value = text(key, from);
    final parsed = value == null ? null : DateTime.tryParse(value);
    if (parsed == null) return null;
    return value!.contains('T')
        ? DateFormat.MMMd(locale).add_Hm().format(parsed)
        : DateFormat.MMMd(locale).format(parsed);
  }

  String? money(String key) {
    final value = fields[key];
    return value is num ? NumberFormat.currency(locale: locale, symbol: '€').format(value) : null;
  }

  String? route(String? from, String? to) => from != null && to != null ? '$from → $to' : from ?? to;

  List<String?> segmentParts(String originKey, String destinationKey, String numberKey, String carrierKey) {
    final segments = (fields['segments'] as List?)?.cast<Map<String, dynamic>>() ?? const [];
    if (segments.isEmpty) return const [];
    final first = segments.first;
    final number = [text(carrierKey, first), text(numberKey, first)].whereType<String>().join(' ');
    return [
      route(text(originKey, first), text(destinationKey, first)),
      day('departure', first),
      number.isEmpty ? null : number,
      if (segments.length > 1) l10n.extractionMoreSegments(segments.length - 1),
    ];
  }

  final parts = switch (kind) {
    'train' => segmentParts('origin', 'destination', 'train_number', 'carrier'),
    'vol' => segmentParts('origin_airport', 'destination_airport', 'flight_number', 'airline'),
    'perturbation' => [
      [text('carrier'), text('service_number')].whereType<String>().join(' '),
      route(text('origin'), text('destination')),
      day('scheduled_departure'),
      if (fields['cancelled'] == true)
        l10n.extractionCancelled
      else if (fields['delay_minutes'] is int)
        l10n.extractionDelay(fields['delay_minutes'] as int),
    ],
    'commande' => [
      if (text('order_reference') != null) l10n.extractionOrder(text('order_reference')!),
      money('total_price'),
      if (day('promised_delivery_by') != null) l10n.extractionDeliveryBy(day('promised_delivery_by')!),
    ],
    'livraison' => [text('carrier'), text('tracking_number'), _deliveryStatus(l10n, text('status')), day('event_date')],
    'remboursement' => [
      if (money('amount') != null) l10n.extractionRefunded(money('amount')!),
      day('refunded_on'),
      if (text('order_reference') != null) l10n.extractionOrder(text('order_reference')!),
    ],
    'retour' => [
      if (text('order_reference') != null) l10n.extractionOrder(text('order_reference')!),
      if (money('expected_refund') != null) l10n.extractionExpectedRefund(money('expected_refund')!),
    ],
    _ => const <String?>[],
  };
  final kept = parts.whereType<String>().where((p) => p.isNotEmpty).toList();
  return kept.isEmpty ? null : kept.join(' · ');
}

String? _deliveryStatus(AppLocalizations l10n, String? status) => switch (status) {
  'expedie' => l10n.deliveryShipped,
  'en_cours' => l10n.deliveryInTransit,
  'livre' => l10n.deliveryDelivered,
  'echec' => l10n.deliveryFailed,
  'retarde' => l10n.deliveryLate,
  _ => null,
};
