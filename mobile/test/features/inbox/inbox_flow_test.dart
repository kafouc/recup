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
}
