import '../../core/api/api_exception.dart';
import '../../l10n/generated/app_localizations.dart';

/// Texte à afficher pour une erreur de l'API, dans la langue de l'utilisateur.
String apiErrorMessage(AppLocalizations l10n, Object error) {
  if (error is! ApiException) return l10n.errorUnknown;
  return switch (error.code) {
    ApiException.invalidCode => l10n.errorInvalidCode,
    ApiException.tooManyRequests => l10n.errorTooManyRequests,
    ApiException.network => l10n.errorNetwork,
    ApiException.aidsEngineUnavailable => l10n.errorAidsUnavailable,
    ApiException.geoUnavailable => l10n.errorGeoUnavailable,
    ApiException.consentRequired => l10n.errorConsentRequired,
    ApiException.consentOutdated => l10n.errorConsentOutdated,
    ApiException.invalidFiche => l10n.errorInvalidFiche,
    ApiException.tripNotFound => l10n.trainNotFound,
    ApiException.claimNotAllowed => l10n.errorClaimNotAllowed,
    _ => l10n.errorUnknown,
  };
}
