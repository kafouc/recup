/// Trains en retard : liste, dossier pré-rempli, suivi de la demande jusqu'à
/// « Argent versé », compléter un trajet, en ajouter un. Aucun réseau.
library;

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:recup/app/app.dart';
import 'package:recup/core/api/api_client.dart';
import 'package:recup/core/auth/auth_controller.dart';
import 'package:recup/core/auth/token_storage.dart';
import 'package:recup/features/aids/aids_repository.dart';
import 'package:recup/features/inbox/inbox_repository.dart';
import 'package:recup/features/profile/profile_repository.dart';
import 'package:recup/features/trains/trains_repository.dart';

import '../../support/fakes.dart';

/// Les montants s'affichent avec une espace insécable avant « € » : on
/// compare les textes en remplaçant toutes les espaces par des espaces simples.
String _plain(String text) => text.replaceAll(RegExp(r'[\u00a0\u202f]'), ' ');

Finder text(String expected) =>
    find.byWidgetPredicate((w) => w is Text && w.data != null && _plain(w.data!) == expected, description: expected);

Finder textContaining(String expected) => find.byWidgetPredicate(
  (w) => w is Text && w.data != null && _plain(w.data!).contains(expected),
  description: expected,
);

void main() {
  late FakeTrainsRepository trains;

  setUp(() => trains = FakeTrainsRepository());

  Future<void> startApp(WidgetTester tester) async {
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
          inboxRepositoryProvider.overrideWithValue(FakeInboxRepository()),
          trainsRepositoryProvider.overrideWithValue(trains),
          tokenStorageProvider.overrideWithValue(InMemoryTokenStorage()),
          apiClientProvider.overrideWithValue(
            ApiClient(baseUrl: 'http://api.test', tokenStorage: InMemoryTokenStorage(), onSessionExpired: () {}),
          ),
        ],
        child: const RecupApp(),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> openTab(WidgetTester tester, String label) async {
    await tester.tap(find.text(label));
    await tester.pumpAndSettle();
  }

  /// Fait défiler l'écran affiché jusqu'à [finder]. On prend la dernière
  /// liste verticale (celle de l'écran du dessus) : les champs de texte ont
  /// aussi un `Scrollable`, mais horizontal.
  Future<void> scrollTo(WidgetTester tester, Finder finder) => tester.scrollUntilVisible(
    finder,
    200,
    scrollable: find.byWidgetPredicate((w) => w is Scrollable && w.axisDirection == AxisDirection.down).last,
  );

  Future<void> tapKey(WidgetTester tester, String key) async {
    await scrollTo(tester, find.byKey(Key(key)));
    await tester.tap(find.byKey(Key(key)));
    await tester.pumpAndSettle();
  }

  testWidgets("l'accueil montre ce que les trains doivent encore", (tester) async {
    trains.trips = [sampleTrip()];
    await startApp(tester);
    expect(text('+ 20,00 € à récupérer sur tes trains'), findsOneWidget);
    expect(text('Déjà récupéré : 0,00 €'), findsOneWidget);
  });

  testWidgets('trajet en retard : montant, dossier à copier, demande suivie jusqu’au versement', (tester) async {
    trains.trips = [sampleTrip()];
    String? copied;
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'Clipboard.setData') copied = (call.arguments as Map)['text'] as String;
      return null;
    });
    addTearDown(() => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, null));

    await startApp(tester);
    await openTab(tester, 'Opportunités');
    await scrollTo(tester, find.byKey(const Key('trip-t1')));
    expect(text('20,00 € à récupérer'), findsOneWidget);
    expect(text('20,00 € à demander'), findsOneWidget);
    await tester.tap(find.byKey(const Key('trip-t1')));
    await tester.pumpAndSettle();

    // Ce que dit la règle, en clair.
    expect(find.text('Paris Gare de Lyon → Lyon Part-Dieu'), findsWidgets); // titre et dossier
    expect(text('20,00 € à demander'), findsOneWidget);
    expect(textContaining('25 % du prix du billet (80,00 €)'), findsOneWidget);
    expect(find.textContaining("d'après l'email de la compagnie"), findsOneWidget);

    // Le dossier : chaque valeur se copie.
    await tapKey(tester, 'copy-reference');
    expect(copied, 'QXZ7KL');
    expect(find.byKey(const Key('open-claim-form')), findsOneWidget);

    // La demande : envoyée, puis argent reçu.
    await tapKey(tester, 'claim-sent');
    expect(trains.claims.last, ('t1', 'envoyee', null));
    expect(find.text('Demande envoyée'), findsOneWidget);

    await tapKey(tester, 'claim-paid');
    expect(find.text('20,00'), findsOneWidget); // prérempli avec le montant attendu
    await tester.tap(find.byKey(const Key('confirm-received')));
    await tester.pumpAndSettle();
    expect(trains.claims.last, ('t1', 'argent_verse', 2000));
    expect(text('Argent versé : 20,00 €'), findsOneWidget);

    // L'onglet Suivi et l'accueil sont à jour.
    await tester.tap(find.byType(BackButton)); // pageBack() cherche l'info-bulle anglaise « Back »
    await tester.pumpAndSettle();
    await openTab(tester, 'Suivi');
    expect(find.byKey(const Key('case-t1')), findsOneWidget);
    expect(text('Argent versé : 20,00 €'), findsOneWidget);
    await openTab(tester, 'Accueil');
    expect(text('Déjà récupéré : 20,00 €'), findsOneWidget);
  });

  testWidgets('trajet incomplet : on complète, seuls les champs changés partent', (tester) async {
    trains.trips = [
      sampleTrip(
        delayMinutes: null,
        compensation: const Compensation(
          scheme: 'g30',
          status: 'a_completer',
          reliability: 'a_saisir',
          missing: ['delay'],
        ),
      ),
    ];
    trains.compensationAfterUpdate = const Compensation(
      scheme: 'g30',
      status: 'a_reclamer',
      reliability: 'calcule',
      percent: 25,
      amountCents: 2000,
      payment: 'au_choix',
    );
    await startApp(tester);
    await openTab(tester, 'Opportunités');
    await scrollTo(tester, find.byKey(const Key('trip-t1')));
    expect(find.text('À compléter'), findsOneWidget);
    await tester.tap(find.byKey(const Key('trip-t1')));
    await tester.pumpAndSettle();
    expect(find.textContaining('le retard à l\'arrivée'), findsOneWidget);
    // Pas de dossier tant qu'il n'y a rien à demander.
    expect(find.byKey(const Key('dossier')), findsNothing);

    await tester.tap(find.byKey(const Key('edit-trip')));
    await tester.pumpAndSettle();
    await scrollTo(tester, find.byKey(const Key('trip-delay')));
    await tester.enterText(find.byKey(const Key('trip-delay')), '75');
    await tapKey(tester, 'save-trip');

    expect(trains.updates.single.$1, 't1');
    expect(trains.updates.single.$2, {'delay_minutes': 75});
    expect(text('20,00 € à demander'), findsOneWidget);
  });

  testWidgets("ajouter un trajet à la main : la date est obligatoire", (tester) async {
    await startApp(tester);
    await openTab(tester, 'Opportunités');
    await scrollTo(tester, find.byKey(const Key('add-trip')));
    expect(find.textContaining('Aucun trajet'), findsOneWidget);
    await tester.tap(find.byKey(const Key('add-trip')));
    await tester.pumpAndSettle();

    await tester.enterText(find.byKey(const Key('trip-train_number')), '6611');
    await tapKey(tester, 'save-trip');
    expect(find.text('Indique la date du voyage.'), findsOneWidget);
    expect(trains.created, isEmpty);

    // Date choisie au calendrier (aujourd'hui), puis l'heure.
    await scrollTo(tester, find.byKey(const Key('trip-departure')));
    await tester.tap(find.byKey(const Key('trip-departure')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    await tapKey(tester, 'save-trip');

    expect(trains.created.single['train_number'], '6611');
    expect(trains.created.single['departure'], matches(RegExp(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00$')));
    // On arrive sur le trajet créé, qui dit ce qui manque.
    expect(find.text('Il manque une information'), findsOneWidget);
  });

  testWidgets('supprimer un trajet demande confirmation', (tester) async {
    trains.trips = [sampleTrip()];
    await startApp(tester);
    await openTab(tester, 'Opportunités');
    await scrollTo(tester, find.byKey(const Key('trip-t1')));
    await tester.tap(find.byKey(const Key('trip-t1')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('delete-trip')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-button')));
    await tester.pumpAndSettle();
    expect(trains.trips, isEmpty);
    expect(find.textContaining('Aucun trajet'), findsOneWidget);
  });
}
