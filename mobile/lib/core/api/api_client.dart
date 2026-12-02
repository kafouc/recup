/// Client HTTP vers l'API Récup.
///
/// Il fait trois choses automatiquement, pour que le reste de l'app n'ait
/// jamais à s'en soucier :
///
/// 1. **Ajoute le jeton d'accès** (`Authorization: Bearer ...`) à chaque requête.
/// 2. **Renouvelle les jetons** quand l'API répond 401 (le jeton d'accès ne vit
///    que 15 minutes) : il appelle `/v1/auth/refresh`, enregistre la nouvelle
///    paire, puis rejoue la requête d'origine. L'utilisateur ne voit rien.
/// 3. **Déconnecte proprement** si le renouvellement échoue (jeton révoqué ou
///    expiré après 30 jours) : les jetons sont effacés et `onSessionExpired`
///    prévient l'app, qui revient à l'écran de connexion.
///
/// Cas délicat : si 3 requêtes reçoivent un 401 en même temps, on ne doit
/// faire **qu'un seul** renouvellement. Sinon, le 2e utiliserait un jeton de
/// rafraîchissement déjà consommé par le 1er, et le serveur croirait à un vol
/// (il révoque alors tout, voir backend/src/recup/auth/service.py). On partage
/// donc le même `Future` de renouvellement entre toutes les requêtes en attente.
library;

import 'package:dio/dio.dart';

import '../auth/token_storage.dart';

class ApiClient {
  ApiClient({
    required String baseUrl,
    required TokenStorage tokenStorage,
    required this.onSessionExpired,
    HttpClientAdapter? adapter,
  }) : _tokens = tokenStorage,
       dio = Dio(
         BaseOptions(
           baseUrl: baseUrl,
           connectTimeout: const Duration(seconds: 10),
           receiveTimeout: const Duration(seconds: 20),
           contentType: Headers.jsonContentType,
         ),
       ) {
    if (adapter != null) dio.httpClientAdapter = adapter;
    dio.interceptors.add(InterceptorsWrapper(onRequest: _addToken, onError: _refreshOn401));
  }

  final Dio dio;
  final TokenStorage _tokens;

  /// Appelée quand le serveur refuse de renouveler la session.
  final void Function() onSessionExpired;

  /// Renouvellement en cours, partagé entre les requêtes (voir plus haut).
  Future<bool>? _refreshing;

  // Marqueurs posés dans `RequestOptions.extra`.
  static const _skipAuth = 'skipAuth';
  static const _retried = 'retried';

  /// Options pour les routes publiques (demander un code, le vérifier...).
  static Options get public => Options(extra: {_skipAuth: true});

  Future<void> _addToken(RequestOptions options, RequestInterceptorHandler handler) async {
    if (options.extra[_skipAuth] != true) {
      final tokens = await _tokens.read();
      if (tokens != null) options.headers['Authorization'] = 'Bearer ${tokens.accessToken}';
    }
    handler.next(options);
  }

  Future<void> _refreshOn401(DioException error, ErrorInterceptorHandler handler) async {
    final options = error.requestOptions;
    final isUnauthorized = error.response?.statusCode == 401;
    if (!isUnauthorized || options.extra[_skipAuth] == true || options.extra[_retried] == true) {
      return handler.next(error);
    }

    final refreshed = await (_refreshing ??= _refresh().whenComplete(() => _refreshing = null));
    if (!refreshed) return handler.next(error);

    // On rejoue la requête d'origine ; _addToken y mettra le nouveau jeton.
    options.extra[_retried] = true;
    try {
      handler.resolve(await dio.fetch<dynamic>(options));
    } on DioException catch (retryError) {
      handler.next(retryError);
    }
  }

  Future<bool> _refresh() async {
    final current = await _tokens.read();
    if (current == null) return false;
    try {
      final response = await dio.post<Map<String, dynamic>>(
        '/v1/auth/refresh',
        data: {'refresh_token': current.refreshToken},
        options: public,
      );
      final data = response.data!;
      await _tokens.write(
        Tokens(accessToken: data['access_token'] as String, refreshToken: data['refresh_token'] as String),
      );
      return true;
    } on DioException catch (error) {
      // Pas de réseau : on garde les jetons, l'utilisateur réessaiera.
      // Refus du serveur (401) : la session est finie.
      if (error.response?.statusCode == 401) {
        await _tokens.clear();
        onSessionExpired();
      }
      return false;
    }
  }
}
