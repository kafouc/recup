/// Parcours complet d'un nouvel utilisateur : connexion -> questionnaire ->
/// résultats -> accueil avec le total. L'API est remplacée par des fausses.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:recup/app/app.dart';
import 'package:recup/core/api/api_client.dart';
import 'package:recup/core/api/api_exception.dart';
import 'package:recup/core/auth/auth_controller.dart';
import 'package:recup/core/auth/auth_repository.dart';
import 'package:recup/core/auth/token_storage.dart';
import 'package:recup/features/aids/aids_repository.dart';
import 'package:recup/features/profile/profile_repository.dart';
import 'package:recup/features/trains/trains_repository.dart';

import '../../support/fakes.dart';

const _newUser = User(id: 'u2', email: 'lea@example.com', locale: 'fr', countryCode: 'FR');

void main() {
  late FakeAuthRepository auth;
  late FakeProfileRepository profiles;
  late FakeAidsRepository aids;

  setUp(() {
    auth = FakeAuthRepository()..signedIn = _newUser;
    profiles = FakeProfileRepository();
    aids = FakeAidsRepository();
  });

  Future<void> pumpApp(WidgetTester tester) async {
    tester.platformDispatcher.localesTestValue = const [Locale('fr', 'FR')];
    addTearDown(tester.platformDispatcher.clearLocalesTestValue);
    // Écran de téléphone assez haut pour voir toutes les options.
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.5;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          authRepositoryProvider.overrideWithValue(auth),
          profileRepositoryProvider.overrideWithValue(profiles),
          aidsRepositoryProvider.overrideWithValue(aids),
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
  }

  Future<void> next(WidgetTester tester) async {
    await tester.tap(find.byKey(const Key('next-button')));
    await tester.pumpAndSettle();
  }

  Future<void> answerUpToHousing(WidgetTester tester, {required String activity}) async {
    // 1. Naissance
    await tester.tap(find.byKey(const Key('birth-month')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('janvier').last);
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('birth-year')), '2003');
    await tester.pumpAndSettle();
    await next(tester);
    // 2. Nationalité
    await tester.tap(find.byKey(const Key('choice-fr')));
    await tester.pumpAndSettle();
    await next(tester);
    // 3. Activité
    await tester.tap(find.byKey(Key('choice-$activity')));
    await tester.pumpAndSettle();
    await next(tester);
  }

  Future<void> answerHousingAndCommune(WidgetTester tester) async {
    // Logement
    await tester.tap(find.byKey(const Key('choice-locataire_vide')));
    await tester.pumpAndSettle();
    expect(tester.widget<FilledButton>(find.byKey(const Key('next-button'))).onPressed, isNull);
    await tester.enterText(find.byKey(const Key('rent')), '550');
    await tester.pumpAndSettle();
    await next(tester);
    // Commune : une seule commune pour ce code postal -> choisie automatiquement.
    await tester.enterText(find.byKey(const Key('postal-code')), '95000');
    await tester.pumpAndSettle();
    expect(find.text('Cergy'), findsOneWidget);
  }

  testWidgets('un nouvel utilisateur remplit le questionnaire et voit ses aides', (tester) async {
    await pumpApp(tester);
    expect(find.text('Question 1 sur 7'), findsOneWidget);
    // Impossible de continuer sans répondre.
    expect(tester.widget<FilledButton>(find.byKey(const Key('next-button'))).onPressed, isNull);

    await answerUpToHousing(tester, activity: 'salarie');
    // Revenus
    await tester.enterText(find.byKey(const Key('income')), '800');
    await tester.pumpAndSettle();
    await next(tester);
    // Foyer : on garde les valeurs par défaut (seul, sans enfant).
    await next(tester);
    await answerHousingAndCommune(tester);

    await tester.tap(find.byKey(const Key('submit-button')));
    await tester.pumpAndSettle();

    expect(profiles.savedJson, {
      'birth_month': '2003-01-01',
      'nationality': 'fr',
      'activity': 'salarie',
      'monthly_net_income_cents': 80000,
      'couple': false,
      'children_count': 0,
      'housing': 'locataire_vide',
      'rent_cents': 55000,
      'postal_code': '95000',
      'commune_code': '95127',
    });
    expect(aids.simulateCalls, 1);
    expect(find.text('Tu as probablement droit à 2 aides'), findsOneWidget);
    expect(find.textContaining('565,32'), findsOneWidget); // total par mois
    expect(find.byKey(const Key('aid-aide_logement')), findsOneWidget);

    // Le bouton est en bas de la liste : on fait défiler jusqu'à lui.
    await tester.scrollUntilVisible(find.byKey(const Key('go-home-button')), 300);
    await tester.tap(find.byKey(const Key('go-home-button')));
    await tester.pumpAndSettle();
    final amount = tester.widget<Text>(find.byKey(const Key('recoverable-amount')));
    expect(amount.data, contains('565,32'));
  });

  testWidgets('un étudiant a les questions études et parents', (tester) async {
    await pumpApp(tester);
    await answerUpToHousing(tester, activity: 'etudiant');
    expect(find.text('Question 4 sur 9'), findsOneWidget);
    await tester.tap(find.byKey(const Key('study-level')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Licence 2').last);
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('choice-public')));
    await tester.pumpAndSettle();
    await next(tester);
    await tester.enterText(find.byKey(const Key('income')), '0');
    await tester.pumpAndSettle();
    await next(tester);
    await next(tester);
    await answerHousingAndCommune(tester);
    await next(tester);
    // Parents : tout est facultatif.
    expect(find.text('Tes parents (pour la bourse)'), findsOneWidget);
    await tester.tap(find.byKey(const Key('submit-button')));
    await tester.pumpAndSettle();
    expect(profiles.savedJson!['study_level'], 'licence_2');
    expect(profiles.savedJson!['parents_annual_income_euros'], isNull);
  });

  testWidgets('si le calcul échoue, le message s\'affiche et on reste sur le questionnaire', (tester) async {
    aids.simulateError = const ApiException(ApiException.aidsEngineUnavailable, statusCode: 503);
    await pumpApp(tester);
    await answerUpToHousing(tester, activity: 'sans_emploi');
    await tester.enterText(find.byKey(const Key('income')), '0');
    await tester.pumpAndSettle();
    await next(tester);
    await next(tester);
    await tester.tap(find.byKey(const Key('choice-heberge_gratuitement')));
    await tester.pumpAndSettle();
    await next(tester);
    await tester.enterText(find.byKey(const Key('postal-code')), '95000');
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('submit-button')));
    await tester.pumpAndSettle();
    expect(find.textContaining('momentanément indisponible'), findsOneWidget);
    expect(find.byKey(const Key('submit-button')), findsOneWidget);
  });
}
