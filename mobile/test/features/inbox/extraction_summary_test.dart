/// Résumé en une ligne de ce que l'IA a lu : une fonction pure, testée sans écran.
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';
import 'package:recup/features/inbox/extraction_summary.dart';
import 'package:recup/l10n/generated/app_localizations.dart';

void main() {
  late AppLocalizations l10n;

  setUpAll(() async {
    await initializeDateFormatting('fr');
    l10n = lookupAppLocalizations(const Locale('fr'));
  });

  String? summary(String kind, Map<String, dynamic>? fields) => extractionSummary(l10n, 'fr', kind, fields);

  test('train aller-retour : premier trajet, puis « +1 autre trajet »', () {
    final text = summary('train', {
      'segments': [
        {
          'carrier': 'TGV INOUI',
          'train_number': '6611',
          'origin': 'Paris',
          'destination': 'Lyon',
          'departure': '2026-12-18T10:12:00',
        },
        {
          'carrier': 'TGV INOUI',
          'train_number': '6640',
          'origin': 'Lyon',
          'destination': 'Paris',
          'departure': '2026-12-21T18:04:00',
        },
      ],
    });
    expect(text, startsWith('Paris → Lyon · '));
    expect(text, contains('10:12'));
    expect(text, endsWith('TGV INOUI 6611 · +1 autre trajet'));
  });

  test('perturbation : retard ou annulation', () {
    expect(
      summary('perturbation', {'carrier': 'TGV', 'service_number': '6611', 'delay_minutes': 72}),
      'TGV 6611 · retard de 72 min',
    );
    expect(
      summary('perturbation', {'service_number': 'EZY4521', 'cancelled': true, 'delay_minutes': 30}),
      'EZY4521 · annulé',
    );
  });

  test('commande, livraison, remboursement', () {
    final order = summary('commande', {
      'order_reference': '405-1',
      'total_price': 64.98,
      'promised_delivery_by': '2026-12-06',
    })!;
    expect(order, startsWith('commande 405-1 · 64,98'));
    expect(order, contains('livraison au plus tard le 6 déc.'));
    expect(summary('livraison', {'carrier': 'Colissimo', 'status': 'livre'}), 'Colissimo · livré');
    expect(summary('remboursement', {'amount': 12.5}), startsWith('12,50'));
  });

  test("rien d'utile : pas de résumé (et jamais d'erreur)", () {
    expect(summary('train', null), isNull);
    expect(summary('train', {'segments': <dynamic>[]}), isNull);
    expect(summary('commande', {'total_price': 'pas un nombre', 'ordered_on': 'pas une date'}), isNull);
    expect(summary('inconnu', {'merchant': 'X'}), isNull);
  });
}
