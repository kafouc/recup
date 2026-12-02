/// Simulation des aides : lancer un calcul, relire le dernier.
library;

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../../core/auth/auth_controller.dart';

/// Une aide détectée. Le montant est `null` quand on ne peut pas l'estimer
/// honnêtement (fiabilité « probable ») : on affiche alors « À vérifier ».
class Aid {
  const Aid({
    required this.id,
    required this.name,
    required this.description,
    required this.reliability,
    required this.monthlyCents,
    required this.yearlyCents,
    required this.explanation,
    required this.infoUrl,
    required this.applyUrl,
  });

  factory Aid.fromJson(Map<String, dynamic> json) => Aid(
    id: json['id'] as String,
    name: json['name'] as String,
    description: json['description'] as String,
    reliability: json['reliability'] as String,
    monthlyCents: json['monthly_cents'] as int?,
    yearlyCents: json['yearly_cents'] as int?,
    explanation: json['explanation'] as String,
    infoUrl: json['info_url'] as String,
    applyUrl: json['apply_url'] as String,
  );

  final String id;
  final String name;
  final String description;
  final String reliability; // "calcule" ou "probable"
  final int? monthlyCents;
  final int? yearlyCents;
  final String explanation;
  final String infoUrl;
  final String applyUrl;

  bool get hasAmount => monthlyCents != null;
}

class AidSimulation {
  const AidSimulation({
    required this.simulatedAt,
    required this.rulesReviewedOn,
    required this.engineVersion,
    required this.totalMonthlyCents,
    required this.totalYearlyCents,
    required this.aids,
  });

  factory AidSimulation.fromJson(Map<String, dynamic> json) => AidSimulation(
    simulatedAt: DateTime.parse(json['simulated_at'] as String).toLocal(),
    rulesReviewedOn: DateTime.parse(json['rules_reviewed_on'] as String),
    engineVersion: json['engine_version'] as String,
    totalMonthlyCents: json['total_monthly_cents'] as int,
    totalYearlyCents: json['total_yearly_cents'] as int,
    aids: [for (final a in (json['aids'] as List).cast<Map<String, dynamic>>()) Aid.fromJson(a)],
  );

  final DateTime simulatedAt;
  final DateTime rulesReviewedOn;
  final String engineVersion;
  final int totalMonthlyCents;
  final int totalYearlyCents;
  final List<Aid> aids;
}

final aidsRepositoryProvider = Provider<AidsRepository>((ref) => AidsRepository(ref.watch(apiClientProvider)));

/// Dernière simulation (ou `null`). Après un nouveau calcul, on fait
/// `ref.invalidate(latestSimulationProvider)` pour que l'accueil se mette à jour.
///
/// Elle dépend de l'utilisateur connecté : à la déconnexion (ou si quelqu'un
/// d'autre se connecte), elle est recalculée, sans jamais montrer les aides
/// de la personne précédente.
final latestSimulationProvider = FutureProvider<AidSimulation?>((ref) async {
  final user = await ref.watch(authControllerProvider.selectAsync((user) => user?.id));
  if (user == null) return null;
  return ref.watch(aidsRepositoryProvider).latest();
});

class AidsRepository {
  AidsRepository(this._api);

  final ApiClient _api;

  Future<AidSimulation> simulate() => _call(() async {
    final response = await _api.dio.post<Map<String, dynamic>>('/v1/me/aids/simulate');
    return AidSimulation.fromJson(response.data!);
  });

  Future<AidSimulation?> latest() => _call(() async {
    try {
      final response = await _api.dio.get<Map<String, dynamic>>('/v1/me/aids/latest');
      return AidSimulation.fromJson(response.data!);
    } on DioException catch (error) {
      if (error.response?.statusCode == 404) return null;
      rethrow;
    }
  });

  Future<T> _call<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}
