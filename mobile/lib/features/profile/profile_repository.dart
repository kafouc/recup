/// Appels à l'API pour le profil et la recherche de commune.
library;

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../../core/auth/auth_controller.dart';
import 'profile_draft.dart';

class Commune {
  const Commune({required this.code, required this.name});

  final String code; // code INSEE
  final String name;
}

final profileRepositoryProvider = Provider<ProfileRepository>((ref) => ProfileRepository(ref.watch(apiClientProvider)));

class ProfileRepository {
  ProfileRepository(this._api);

  final ApiClient _api;

  /// Le profil enregistré, ou `null` s'il n'y en a pas encore.
  Future<ProfileDraft?> load() => _call(() async {
    try {
      final response = await _api.dio.get<Map<String, dynamic>>('/v1/me/profile');
      return ProfileDraft.fromJson(response.data!);
    } on DioException catch (error) {
      if (error.response?.statusCode == 404) return null;
      rethrow;
    }
  });

  Future<void> save(ProfileDraft draft) => _call(() async {
    await _api.dio.put<void>('/v1/me/profile', data: draft.toJson());
  });

  Future<List<Commune>> communes(String postalCode) => _call(() async {
    final response = await _api.dio.get<List<dynamic>>(
      '/v1/geo/communes',
      queryParameters: {'code_postal': postalCode},
    );
    return [
      for (final item in response.data!.cast<Map<String, dynamic>>())
        Commune(code: item['code'] as String, name: item['name'] as String),
    ];
  });

  Future<T> _call<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}
