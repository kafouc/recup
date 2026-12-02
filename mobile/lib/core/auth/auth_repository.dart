/// Appels à l'API liés au compte et à la connexion.
///
/// Les écrans ne parlent jamais à Dio directement : ils passent par ce
/// "repository". Avantages : les erreurs sont toutes converties en
/// [ApiException], et les tests peuvent remplacer cette classe par une fausse.
library;

import 'package:dio/dio.dart';

import '../api/api_client.dart';
import '../api/api_exception.dart';
import 'token_storage.dart';

class User {
  const User({
    required this.id,
    required this.email,
    required this.locale,
    required this.countryCode,
    this.hasProfile = false,
  });

  factory User.fromJson(Map<String, dynamic> json) => User(
    id: json['id'] as String,
    email: json['email'] as String,
    locale: json['locale'] as String,
    countryCode: json['country_code'] as String,
    hasProfile: json['has_profile'] as bool? ?? false,
  );

  final String id;
  final String email;
  final String locale;
  final String countryCode;

  /// `false` tant que le questionnaire n'a pas été rempli : le routeur
  /// envoie alors vers le questionnaire au lieu de l'accueil.
  final bool hasProfile;

  User copyWith({bool? hasProfile}) =>
      User(id: id, email: email, locale: locale, countryCode: countryCode, hasProfile: hasProfile ?? this.hasProfile);
}

class LoginResult {
  const LoginResult({required this.user, required this.isNewUser});

  final User user;
  final bool isNewUser;
}

class AuthRepository {
  AuthRepository(this._api, this._tokens);

  final ApiClient _api;
  final TokenStorage _tokens;

  Future<void> requestCode(String email) => _call(() async {
    await _api.dio.post<void>('/v1/auth/code', data: {'email': email}, options: ApiClient.public);
  });

  Future<LoginResult> verifyCode(String email, String code, {String? deviceLabel}) => _call(() async {
    final response = await _api.dio.post<Map<String, dynamic>>(
      '/v1/auth/verify',
      data: {'email': email, 'code': code, 'device_label': ?deviceLabel},
      options: ApiClient.public,
    );
    final data = response.data!;
    await _tokens.write(
      Tokens(accessToken: data['access_token'] as String, refreshToken: data['refresh_token'] as String),
    );
    return LoginResult(
      user: User.fromJson(data['user'] as Map<String, dynamic>),
      isNewUser: data['is_new_user'] as bool,
    );
  });

  /// Le compte connecté, ou `null` si aucun jeton n'est enregistré.
  Future<User?> currentUser() async {
    if (await _tokens.read() == null) return null;
    return _call(() async {
      final response = await _api.dio.get<Map<String, dynamic>>('/v1/me');
      return User.fromJson(response.data!);
    });
  }

  Future<void> logout() async {
    final tokens = await _tokens.read();
    await _tokens.clear();
    if (tokens == null) return;
    try {
      await _api.dio.post<void>(
        '/v1/auth/logout',
        data: {'refresh_token': tokens.refreshToken},
        options: ApiClient.public,
      );
    } on DioException {
      // Hors ligne : les jetons sont déjà effacés du téléphone, c'est l'essentiel.
    }
  }

  Future<T> _call<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}
