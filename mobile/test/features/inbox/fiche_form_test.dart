/// Le brouillon de fiche : passage JSON du serveur <-> valeurs du formulaire.
/// Des fonctions pures, testées sans écran.
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:recup/features/inbox/fiche_form.dart';

void main() {
  test('montants : virgule, point, espaces, euro ; vide = null ; illisible = NaN', () {
    expect(parseAmount('87,40'), 87.4);
    expect(parseAmount('87.4'), 87.4);
    expect(parseAmount('1 234,50 €'), 1234.5);
    expect(parseAmount('12 EUR'), 12);
    expect(parseAmount('  '), isNull);
    expect(parseAmount('douze')!.isNaN, isTrue);
    expect(parseAmount('12,345')!.isNaN, isTrue, reason: 'pas plus de deux décimales');
  });

  test('train : la fiche du serveur revient identique après un aller-retour', () {
    final json = {
      'booking_reference': 'QXK7PL',
      'total_price': 87.4,
      'segments': [
        {
          'carrier': 'TGV INOUI',
          'train_number': '6611',
          'origin': 'Paris Gare de Lyon',
          'destination': 'Lyon Part-Dieu',
          'departure': '2026-12-18T10:12:00',
          'arrival': '2026-12-18T12:08:00',
        },
      ],
    };
    final draft = FicheDraft.fromJson(ficheSpecs['train']!, json);
    expect(draft.values['total_price'], '87,40', reason: 'affiché à la française');
    expect(draft.segments.single['departure'], DateTime(2026, 12, 18, 10, 12));
    expect(draft.toJson(), json);
  });

  test("train vide : un premier trajet à remplir, mais rien d'inventé à l'envoi", () {
    final draft = FicheDraft.fromJson(ficheSpecs['train']!, null);
    expect(draft.segments, hasLength(1));
    expect(draft.toJson(), {'booking_reference': null, 'total_price': null, 'segments': <dynamic>[]});

    for (var i = 0; i < 10; i++) {
      draft.addSegment();
    }
    expect(draft.segments, hasLength(FicheSpec.maxSegments), reason: 'pas plus que le serveur');
  });

  test('corrections : texte nettoyé, montant illisible ignoré, articles un par ligne', () {
    final draft = FicheDraft.fromJson(ficheSpecs['commande']!, {
      'merchant': 'Amazon',
      'items': ['Câble USB-C'],
    });
    draft.values['merchant'] = '  Fnac  ';
    draft.values['total_price'] = '29,99';
    draft.values['ordered_on'] = DateTime(2026, 12, 1);
    draft.items = 'Câble USB-C\n\n  Chargeur  \n';
    expect(draft.toJson(), {
      'merchant': 'Fnac',
      'order_reference': null,
      'ordered_on': '2026-12-01',
      'total_price': 29.99,
      'promised_delivery_by': null,
      'items': ['Câble USB-C', 'Chargeur'],
    });

    draft.values['total_price'] = 'trente';
    expect(draft.toJson()['total_price'], isNull);
  });

  test('perturbation : choix, minutes et case à cocher', () {
    final draft = FicheDraft.fromJson(ficheSpecs['perturbation']!, {
      'mode': 'avion', // valeur inconnue : pas de choix présélectionné
      'delay_minutes': 72,
      'cancelled': null,
    });
    expect(draft.values['mode'], isNull);
    expect(draft.values['delay_minutes'], '72');
    expect(draft.values['cancelled'], isFalse);
    draft.values['mode'] = 'train';
    final json = draft.toJson();
    expect(json['mode'], 'train');
    expect(json['delay_minutes'], 72);
    expect(json['cancelled'], isFalse);
  });

  test('chaque type de fiche a une description', () {
    expect(
      ficheSpecs.keys,
      containsAll(['train', 'vol', 'perturbation', 'commande', 'livraison', 'remboursement', 'retour']),
    );
  });
}
