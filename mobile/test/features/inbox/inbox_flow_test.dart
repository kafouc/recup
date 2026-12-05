/// Écran « Mes emails » : accord, adresse, liste, suppression, arrêt.
/// L'API est remplacée par des fausses (aucun réseau).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:recup/app/app.dart';
import 'package:recup/core/api/api_client.dart';
import 'package:recup/core/api/api_exception.dart';
import 'package:recup/core/auth/auth_controller.dart';
import 'package:recup/core/auth/token_storage.dart';
import 'package:recup/features/aids/aids_repository.dart';
import 'package:recup/features/inbox/inbox_repository.dart';
import 'package:recup/features/inbox/inbox_screen.dart';
import 'package:recup/features/profile/profile_repository.dart';
import 'package:recup/features/trains/trains_repository.dart';

import '../../support/fakes.dart';

void main() {
  late FakeInboxRepository inbox;

  setUp(() => inbox = FakeInboxRepository());

  /// Démarre l'app connectée, puis ouvre « Mes emails » depuis l'onglet Opportunités.
  Future<void> openInbox(WidgetTester tester) async {
    tester.platformDispatcher.localesTestValue = const [Locale('fr', 'FR')];
    addTearDown(tester.platformDispatcher.clearLocalesTestValue);
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.5;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          authRepositoryProvider.overrideWithValue(FakeAuthRepository()..signedIn = userWithProfile),
          profileRepositoryProvider.overrideWithValue(FakeProfileRepository()),
          aidsRepositoryProvider.overrideWithValue(FakeAidsRepository()),
          inboxRepositoryProvider.overrideWithValue(inbox),
          trainsRepositoryProvider.overrideWithValue(FakeTrainsRepository()),
          tokenStorageProvider.overrideWithValue(InMemoryTokenStorage()),
          apiClientProvider.overrideWithValue(
            ApiClient(baseUrl: 'http://api.test', tokenStorage: InMemoryTokenStorage(), onSessionExpired: () {}),
          ),
        ],
        child: const RecupApp(),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Opportunités'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('open-inbox')));
    await tester.pumpAndSettle();
  }

  /// Fait défiler l'écran « Mes emails » jusqu'à [finder] : une liste ne
  /// construit que ce qui est visible.
  Future<void> scrollTo(WidgetTester tester, Finder finder) => tester.scrollUntilVisible(
    finder,
    200,
    scrollable: find.descendant(of: find.byType(InboxScreen), matching: find.byType(Scrollable)).first,
  );

  Future<void> confirmDialog(WidgetTester tester) async {
    await tester.tap(find.byKey(const Key('confirm-button')));
    await tester.pumpAndSettle();
  }

  testWidgets("sans accord : on explique, puis l'adresse apparaît après « J'accepte »", (tester) async {
    await openInbox(tester);
    expect(find.text('Avant de commencer'), findsOneWidget);
    expect(find.textContaining('Gmail (Google, États-Unis)'), findsOneWidget);
    expect(find.byKey(const Key('forwarding-address')), findsNothing);
    await scrollTo(tester, find.text('Version du texte : $consentTextVersion'));

    await tester.tap(find.byKey(const Key('consent-accept')));
    await tester.pumpAndSettle();

    expect(inbox.consent, isTrue);
    expect(find.text('recup.test+abcdefghjk@gmail.com'), findsOneWidget);
    expect(find.textContaining('Aucun email reçu'), findsOneWidget);
  });

  testWidgets('accord refusé par le serveur (texte périmé) : message clair', (tester) async {
    inbox.grantError = const ApiException(ApiException.consentOutdated, statusCode: 409);
    await openInbox(tester);
    await scrollTo(tester, find.byKey(const Key('consent-accept')));
    await tester.tap(find.byKey(const Key('consent-accept')));
    await tester.pumpAndSettle();
    expect(find.text("Le texte de l'accord a changé : mets l'application à jour."), findsOneWidget);
    expect(find.byKey(const Key('consent-accept')), findsOneWidget);
  });

  testWidgets('liste des emails, code Gmail, refus expliqué, suppression', (tester) async {
    inbox
      ..consent = true
      ..emails = [
        sampleEmail(
          id: 'c',
          kind: 'confirmation_transfert',
          merchant: 'Gmail',
          subject: '(#123456789) Confirmation de transfert Gmail',
          confirmationCode: '123456789',
        ),
        sampleEmail(id: 'a'),
        sampleEmail(
          id: 'r',
          status: 'refuse',
          kind: null,
          merchant: null,
          subject: null,
          rejectionReason: 'expediteur_non_autorise',
        ),
      ];
    await openInbox(tester);

    expect(find.text('Code Gmail : 123456789'), findsOneWidget);
    expect(find.text('SNCF Connect'), findsOneWidget);
    expect(find.textContaining('Train ·'), findsOneWidget);
    await scrollTo(tester, find.text("Refusé : on n'a pas pu vérifier que l'email vient de toi"));
    expect(find.text("Refusé : on n'a pas pu vérifier que l'email vient de toi"), findsOneWidget);

    await scrollTo(tester, find.byKey(const Key('delete-a')));
    await tester.tap(find.byKey(const Key('delete-a')));
    await tester.pumpAndSettle();
    expect(inbox.emails.map((e) => e.id), ['c', 'r']);
    expect(find.text('SNCF Connect'), findsNothing);
  });

  testWidgets("ce que l'IA a lu s'affiche, présenté comme « à vérifier »", (tester) async {
    inbox
      ..consent = true
      ..emails = [
        sampleEmail(
          id: 't',
          extraction: const EmailExtraction(
            status: 'extrait',
            extractor: 'ollama:test',
            fields: {
              'booking_reference': 'QXZ7KL',
              'total_price': 87.4,
              'segments': [
                {
                  'carrier': 'TGV INOUI',
                  'train_number': '6611',
                  'origin': 'Paris Gare de Lyon',
                  'destination': 'Lyon Part-Dieu',
                  'departure': '2026-12-18T10:12:00',
                  'arrival': null,
                },
              ],
            },
          ),
        ),
        sampleEmail(
          id: 'v',
          merchant: 'Ouigo',
          extraction: const EmailExtraction(status: 'vide', extractor: 'ollama:test', fields: null),
        ),
        sampleEmail(
          id: 's',
          kind: 'commande',
          merchant: 'Boutique Exemple',
          extraction: const EmailExtraction(status: 'suspect', extractor: 'ollama:test', fields: null),
        ),
      ];
    await openInbox(tester);

    final summary = tester.widget<Text>(find.byKey(const Key('extraction-t'))).data!;
    expect(summary, contains('Paris Gare de Lyon → Lyon Part-Dieu'));
    expect(summary, contains('TGV INOUI 6611'));
    expect(summary, contains('10:12'));
    expect(find.text('Lu automatiquement : vérifie ces informations.'), findsOneWidget);
    await scrollTo(tester, find.text("Rien de sûr n'a pu être lu automatiquement dans cet email."));
    expect(find.byKey(const Key('extraction-v')), findsNothing);
    await scrollTo(tester, find.byKey(const Key('suspect-s')));
    expect(find.textContaining('ressemblent à des ordres donnés à une IA'), findsOneWidget);
    expect(find.byKey(const Key('extraction-s')), findsNothing);
  });

  testWidgets("changer d'adresse demande confirmation", (tester) async {
    inbox.consent = true;
    await openInbox(tester);

    await tester.tap(find.byKey(const Key('regenerate-address')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Annuler'));
    await tester.pumpAndSettle();
    expect(inbox.regenerations, 0);

    await tester.tap(find.byKey(const Key('regenerate-address')));
    await tester.pumpAndSettle();
    await confirmDialog(tester);
    expect(inbox.regenerations, 1);
    expect(find.text('recup.test+newtoken1@gmail.com'), findsOneWidget);
  });

  testWidgets("arrêter le transfert efface tout et revient à l'accord", (tester) async {
    inbox
      ..consent = true
      ..emails = [sampleEmail(id: 'a')];
    await openInbox(tester);

    await scrollTo(tester, find.byKey(const Key('stop-forwarding')));
    await tester.tap(find.byKey(const Key('stop-forwarding')));
    await tester.pumpAndSettle();
    await confirmDialog(tester);

    expect(inbox.consent, isFalse);
    expect(inbox.emails, isEmpty);
    expect(find.text('Avant de commencer'), findsOneWidget);
  });

  group('fiche à vérifier', () {
    const aiFiche = {
      'booking_reference': 'QXK7PL',
      'total_price': 78.4,
      'segments': [
        {
          'carrier': 'TGV INOUI',
          'train_number': '6611',
          'origin': 'Paris',
          'destination': 'Lyon',
          'departure': '2026-12-18T10:12:00',
          'arrival': '2026-12-18T12:08:00',
        },
      ],
    };

    testWidgets("on corrige le prix lu par l'IA, on valide : la fiche part au serveur", (tester) async {
      inbox
        ..consent = true
        ..emails = [
          sampleEmail(
            id: 'a',
            extraction: const EmailExtraction(status: 'extrait', fields: aiFiche, extractor: 'ollama'),
          ),
        ];
      await openInbox(tester);
      await scrollTo(tester, find.byKey(const Key('review-a')));
      expect(
        find.descendant(of: find.byKey(const Key('review-a')), matching: find.text('Vérifier la fiche')),
        findsOneWidget,
      );

      await tester.tap(find.byKey(const Key('review-a')));
      await tester.pumpAndSettle();
      expect(find.textContaining("Voici ce que l'IA a lu"), findsOneWidget);
      expect(find.text('78,40'), findsOneWidget);

      await tester.enterText(find.byKey(const Key('field-total_price')), '87,40');
      await tester.ensureVisible(find.byKey(const Key('confirm-fiche')));
      await tester.tap(find.byKey(const Key('confirm-fiche')));
      await tester.pumpAndSettle();

      final sent = inbox.confirmedFiches['a']!;
      expect(sent['total_price'], 87.4);
      expect(sent['booking_reference'], 'QXK7PL');
      expect((sent['segments'] as List).single, (aiFiche['segments']! as List).single);
      expect(find.byType(InboxScreen), findsOneWidget, reason: "retour à la liste");
      await scrollTo(tester, find.byKey(const Key('confirmed-a')));
      expect(find.text('✓ Vérifié par toi.'), findsOneWidget);
      expect(find.text('Modifier la fiche'), findsOneWidget);
    });

    testWidgets('montant illisible : rien ne part, message sous le champ', (tester) async {
      inbox
        ..consent = true
        ..emails = [sampleEmail(id: 'a')];
      await openInbox(tester);
      await scrollTo(tester, find.byKey(const Key('review-a')));
      expect(find.text('Remplir la fiche'), findsOneWidget, reason: "rien n'a été lu");
      await tester.tap(find.byKey(const Key('review-a')));
      await tester.pumpAndSettle();
      expect(find.textContaining("Rien n'a été lu automatiquement"), findsOneWidget);

      await tester.enterText(find.byKey(const Key('field-total_price')), 'trente euros');
      await tester.ensureVisible(find.byKey(const Key('confirm-fiche')));
      await tester.tap(find.byKey(const Key('confirm-fiche')));
      await tester.pumpAndSettle();
      expect(inbox.confirmedFiches, isEmpty);
      expect(find.text('Montant invalide (exemple : 12,50)'), findsOneWidget);
    });

    testWidgets("email suspect : la fiche n'est pas pré-remplie", (tester) async {
      inbox
        ..consent = true
        ..emails = [
          sampleEmail(
            id: 'a',
            extraction: const EmailExtraction(status: 'suspect', fields: null, extractor: 'ollama'),
          ),
        ];
      await openInbox(tester);
      await scrollTo(tester, find.byKey(const Key('review-a')));
      await tester.tap(find.byKey(const Key('review-a')));
      await tester.pumpAndSettle();
      expect(find.textContaining('semblait donner des ordres'), findsOneWidget);
    });

    testWidgets("pas de bouton pour un email refusé ou d'un type sans fiche", (tester) async {
      inbox
        ..consent = true
        ..emails = [
          sampleEmail(id: 'c', kind: 'confirmation_transfert', confirmationCode: '123456789'),
          sampleEmail(id: 'r', status: 'refuse', rejectionReason: 'expediteur_non_autorise'),
        ];
      await openInbox(tester);
      expect(find.byKey(const Key('review-c')), findsNothing);
      expect(find.byKey(const Key('review-r')), findsNothing);
    });
  });
}
