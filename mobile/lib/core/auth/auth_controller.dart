/// État de connexion de l'app, partagé partout grâce à Riverpod.
///
/// Riverpod en deux mots : un "provider" est une valeur globale *déclarée*
/// (pas une variable globale modifiable). Les widgets la lisent avec
/// `ref.watch(...)` et se reconstruisent quand elle change. Dans les tests,
/// on remplace n'importe quel provider par une fausse version (`overrides`).
///
/// [authControllerProvider] vaut :
/// - `AsyncLoading` au démarrage, pendant qu'on vérifie les jetons enregistrés ;
/// - `AsyncData(null)` si personne n'est connecté ;
/// - `AsyncData(user)` si quelqu'un est connecté.
/// Le routeur (app/router.dart) s'en sert pour choisir l'écran à afficher.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../api/api_exception.dart';
import '../config.dart';
import 'auth_repository.dart';
import 'token_storage.dart';

final appConfigProvider = Provider<AppConfig>((ref) => AppConfig.fromEnvironment());

final tokenStorageProvider = Provider<TokenStorage>((ref) => SecureTokenStorage());

final apiClientProvider = Provider<ApiClient>((ref) {
  return ApiClient(
    baseUrl: ref.watch(appConfigProvider).apiBaseUrl,
    tokenStorage: ref.watch(tokenStorageProvider),
    // Session expirée côté serveur : on repasse l'app en "déconnecté".
    onSessionExpired: () => ref.read(authControllerProvider.notifier).sessionExpired(),
  );
});

final authRepositoryProvider = Provider<AuthRepository>((ref) {
  return AuthRepository(ref.watch(apiClientProvider), ref.watch(tokenStorageProvider));
});

final authControllerProvider = AsyncNotifierProvider<AuthController, User?>(AuthController.new);

class AuthController extends AsyncNotifier<User?> {
  @override
  Future<User?> build() async {
    try {
      return await ref.read(authRepositoryProvider).currentUser();
    } on ApiException {
      // Serveur injoignable au démarrage : on affiche la connexion, mais on
      // n'efface PAS les jetons (ils resserviront au prochain lancement).
      // Un vrai mode hors ligne viendra plus tard.
      return null;
    }
  }

  Future<void> requestCode(String email) => ref.read(authRepositoryProvider).requestCode(email);

  /// Renvoie `true` si c'est une première connexion (compte tout juste créé).
  Future<bool> verifyCode(String email, String code) async {
    final result = await ref.read(authRepositoryProvider).verifyCode(email, code);
    state = AsyncData(result.user);
    return result.isNewUser;
  }

  Future<void> logout() async {
    await ref.read(authRepositoryProvider).logout();
    state = const AsyncData(null);
  }

  void sessionExpired() => state = const AsyncData(null);

  /// Appelée après l'enregistrement du questionnaire : le routeur arrête
  /// alors de rediriger vers le questionnaire.
  void profileSaved() {
    final user = state.value;
    if (user != null) state = AsyncData(user.copyWith(hasProfile: true));
  }
}
