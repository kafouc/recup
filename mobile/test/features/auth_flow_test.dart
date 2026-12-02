/// Test de bout en bout de la connexion, côté app : email -> code -> accueil.
/// L'API est remplacée par une fausse ([_FakeAuthRepository]).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:go_router/go_router.dart';
import 'package:recup/app/app.dart';
import 'package:recup/app/router.dart';
import 'package:recup/core/api/api_client.dart';
import 'package:recup/core/api/api_exception.dart';
import 'package:recup/core/auth/auth_controller.dart';
import 'package:recup/core/auth/auth_repository.dart';
import 'package:recup/core/auth/token_storage.dart';

const _user = User(id: 'u1', email: 'jean@example.com', locale: 'fr', countryCode: 'FR');

class _FakeAuthRepository implements AuthRepository {
  User? signedIn;
  final List<String> requestedCodes = [];

  @override
  Future<void> requestCode(String email) async => requestedCodes.add(email);

  @override
  Future<LoginResult> verifyCode(String email, String code, {String? deviceLabel}) async {
    if (code != '123456') throw const ApiException(ApiException.invalidCode, statusCode: 400);
    signedIn = _user;
    return const LoginResult(user: _user, isNewUser: true);
  }

  @override
  Future<User?> currentUser() async => signedIn;

  @override
  Future<void> logout() async => signedIn = null;
}

void main() {
  late _FakeAuthRepository repository;

  Future<void> pumpApp(WidgetTester tester) async {
    // Le téléphone de test est réglé en anglais par défaut : on le passe en français.
    tester.platformDispatcher.localesTestValue = const [Locale('fr', 'FR')];
    addTearDown(tester.platformDispatcher.clearLocalesTestValue);
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          authRepositoryProvider.overrideWithValue(repository),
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

  setUp(() => repository = _FakeAuthRepository());

  testWidgets('connexion complète puis déconnexion', (tester) async {
    await pumpApp(tester);
    expect(find.text('Recevoir mon code'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('email-field')), '  jean@example.com ');
    await tester.tap(find.byKey(const Key('send-code-button')));
    await tester.pumpAndSettle();
    expect(repository.requestedCodes, ['jean@example.com']);
    expect(find.textContaining('jean@example.com'), findsOneWidget);

    // 6 chiffres saisis : l'envoi est automatique.
    await tester.enterText(find.byKey(const Key('code-field')), '123456');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('recoverable-amount')), findsOneWidget);
    expect(find.text('Accueil'), findsOneWidget);

    await tester.tap(find.byTooltip('Se déconnecter'));
    await tester.pumpAndSettle();
    expect(find.text('Recevoir mon code'), findsOneWidget);
  });

  testWidgets('refuse un email invalide sans appeler l\'API', (tester) async {
    await pumpApp(tester);
    await tester.enterText(find.byKey(const Key('email-field')), 'pas-un-email');
    await tester.tap(find.byKey(const Key('send-code-button')));
    await tester.pumpAndSettle();
    expect(find.text('Cette adresse email n\'est pas valide.'), findsOneWidget);
    expect(repository.requestedCodes, isEmpty);
  });

  testWidgets('affiche une erreur si le code est faux', (tester) async {
    await pumpApp(tester);
    await tester.enterText(find.byKey(const Key('email-field')), 'jean@example.com');
    await tester.tap(find.byKey(const Key('send-code-button')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('code-field')), '000000');
    await tester.pumpAndSettle();
    expect(find.text('Code invalide ou expiré.'), findsOneWidget);
  });

  testWidgets('une personne déjà connectée arrive directement sur l\'accueil', (tester) async {
    repository.signedIn = _user;
    await pumpApp(tester);
    expect(find.byKey(const Key('recoverable-amount')), findsOneWidget);
  });

  testWidgets('l\'écran du code sans email renvoie vers la saisie de l\'email', (tester) async {
    await pumpApp(tester);
    final router = GoRouter.of(tester.element(find.byKey(const Key('email-field'))));
    router.go(Routes.loginCode);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('email-field')), findsOneWidget);
    expect(find.byKey(const Key('code-field')), findsNothing);
  });
}
