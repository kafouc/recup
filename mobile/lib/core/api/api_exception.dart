/// Erreur renvoyée par l'API, sous une forme simple à exploiter dans l'app.
///
/// L'API répond toujours `{"error": {"code": "...", "message": "..."}}` en
/// cas d'erreur métier. On ne garde que le `code` (stable) : les textes
/// affichés viennent des traductions de l'app, pas du serveur.
library;

import 'package:dio/dio.dart';

class ApiException implements Exception {
  const ApiException(this.code, {this.statusCode});

  /// Codes connus. Les autres arrivent tels quels dans [code].
  static const invalidCode = 'invalid_code';
  static const tooManyRequests = 'too_many_requests';
  static const aidsEngineUnavailable = 'aids_engine_unavailable';
  static const geoUnavailable = 'geo_unavailable';
  static const consentRequired = 'consent_required';
  static const consentOutdated = 'consent_outdated';
  static const invalidFiche = 'invalid_fiche';
  static const tripNotFound = 'trip_not_found';
  static const claimNotAllowed = 'claim_not_allowed';
  static const network = 'network';
  static const unknown = 'unknown';

  final String code;
  final int? statusCode;

  /// Traduit n'importe quelle erreur Dio en [ApiException].
  factory ApiException.fromDio(DioException error) {
    final response = error.response;
    if (response == null) {
      // Pas de réponse du tout : pas de réseau, serveur injoignable, délai dépassé.
      return const ApiException(network);
    }
    final data = response.data;
    if (data is Map && data['error'] is Map && data['error']['code'] is String) {
      return ApiException(data['error']['code'] as String, statusCode: response.statusCode);
    }
    return ApiException(unknown, statusCode: response.statusCode);
  }

  @override
  String toString() => 'ApiException($code, $statusCode)';
}
