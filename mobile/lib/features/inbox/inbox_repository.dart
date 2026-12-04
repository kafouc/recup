/// Emails transférés : accord, adresse de transfert, liste des emails reçus.
///
/// Rien n'est lu sans l'accord explicite de l'utilisateur. L'accord est lié
/// à une version précise du texte affiché ([consentTextVersion]) : si le
/// texte change, il faut le redemander (le serveur refuse l'ancienne version).
library;

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../../core/auth/auth_controller.dart';

/// Version du texte d'accord affiché dans l'app. À changer EN MÊME TEMPS
/// que `CURRENT_TEXT_VERSIONS` côté serveur (recup/consents/service.py).
const consentTextVersion = '2026-12-ia';
const _purpose = 'traitement_emails';

/// Ce que l'IA a lu dans un email (étape 3). Chaque valeur a été retrouvée
/// dans le texte de l'email par le serveur ; ce qui n'y était pas est absent.
class EmailExtraction {
  const EmailExtraction({required this.status, required this.fields, required this.extractor, this.confirmed = false});

  factory EmailExtraction.fromJson(Map<String, dynamic> json) => EmailExtraction(
    status: json['status'] as String,
    fields: json['fields'] as Map<String, dynamic>?,
    extractor: json['extractor'] as String,
    confirmed: json['confirmed'] as bool? ?? false,
  );

  /// "extrait" (fiche utile), "vide" (rien de sûr dans l'email) ou
  /// "suspect" (l'email essaie de donner des ordres à l'IA : pas lu).
  final String status;

  bool get isSuspect => status == 'suspect';
  final Map<String, dynamic>? fields;
  final String extractor;

  /// Vérifiée (et peut-être corrigée) par l'utilisateur : [fields] est alors
  /// SA version, la seule qui servira à une démarche.
  final bool confirmed;
}

/// Un email reçu sur l'adresse de transfert, tel que le serveur l'a compris.
class InboundEmail {
  const InboundEmail({
    required this.id,
    required this.receivedAt,
    required this.status,
    required this.rejectionReason,
    required this.forwardingMode,
    required this.kind,
    required this.merchant,
    required this.subject,
    required this.confirmationCode,
    this.extraction,
  });

  factory InboundEmail.fromJson(Map<String, dynamic> json) => InboundEmail(
    id: json['id'] as String,
    receivedAt: DateTime.parse(json['received_at'] as String).toLocal(),
    status: json['status'] as String,
    rejectionReason: json['rejection_reason'] as String?,
    forwardingMode: json['forwarding_mode'] as String?,
    kind: json['kind'] as String?,
    merchant: json['merchant'] as String?,
    subject: json['subject'] as String?,
    confirmationCode: json['confirmation_code'] as String?,
    extraction: json['extraction'] == null
        ? null
        : EmailExtraction.fromJson(json['extraction'] as Map<String, dynamic>),
  );

  final String id;
  final DateTime receivedAt;

  /// "analyse" (reconnu), "non_reconnu" (gardé mais pas encore compris),
  /// "refuse" (pas gardé : expéditeur non vérifié, trop gros...).
  final String status;
  final String? rejectionReason;
  final String? forwardingMode;
  final String? kind;
  final String? merchant;
  final String? subject;
  final String? confirmationCode;
  final EmailExtraction? extraction;

  bool get isRefused => status == 'refuse';
}

class Inbox {
  const Inbox({required this.address, required this.emails});

  factory Inbox.fromJson(Map<String, dynamic> json) => Inbox(
    address: json['address'] as String,
    emails: [for (final e in (json['emails'] as List).cast<Map<String, dynamic>>()) InboundEmail.fromJson(e)],
  );

  final String address;
  final List<InboundEmail> emails;

  /// Dernier code de confirmation envoyé par Gmail (transfert automatique).
  String? get latestConfirmationCode {
    for (final email in emails) {
      if (email.confirmationCode != null) return email.confirmationCode;
    }
    return null;
  }
}

/// Ce que l'écran doit montrer : la demande d'accord, ou la boîte.
sealed class InboxView {
  const InboxView();
}

final class InboxNeedsConsent extends InboxView {
  const InboxNeedsConsent();
}

final class InboxReady extends InboxView {
  const InboxReady(this.inbox);
  final Inbox inbox;
}

final inboxRepositoryProvider = Provider<InboxRepository>((ref) => InboxRepository(ref.watch(apiClientProvider)));

/// État de l'écran « Mes emails ». Après une action (accord, suppression...),
/// on fait `ref.invalidate(inboxViewProvider)` pour recharger.
/// Comme pour les aides, il dépend de l'utilisateur connecté.
final inboxViewProvider = FutureProvider<InboxView?>((ref) async {
  final user = await ref.watch(authControllerProvider.selectAsync((user) => user?.id));
  if (user == null) return null;
  final repository = ref.watch(inboxRepositoryProvider);
  if (!await repository.hasConsent()) return const InboxNeedsConsent();
  return InboxReady(await repository.inbox());
});

class InboxRepository {
  InboxRepository(this._api);

  final ApiClient _api;

  /// Vrai si l'accord est donné POUR LA VERSION ACTUELLE du texte.
  Future<bool> hasConsent() => _call(() async {
    final response = await _api.dio.get<List<dynamic>>('/v1/me/consents');
    final consents = response.data!.cast<Map<String, dynamic>>();
    return consents.any((c) => c['purpose'] == _purpose && c['granted'] == true);
  });

  Future<void> grantConsent() => _call(() async {
    await _api.dio.put<void>('/v1/me/consents/$_purpose', data: {'text_version': consentTextVersion});
  });

  /// Retire l'accord : le serveur efface l'adresse et tous les emails reçus.
  Future<void> revokeConsent() => _call(() async {
    await _api.dio.delete<void>('/v1/me/consents/$_purpose');
  });

  Future<Inbox> inbox() => _call(() async {
    final response = await _api.dio.get<Map<String, dynamic>>('/v1/me/inbox');
    return Inbox.fromJson(response.data!);
  });

  /// Nouvelle adresse ; l'ancienne ne marche plus (utile si elle a fuité).
  Future<String> regenerateAddress() => _call(() async {
    final response = await _api.dio.post<Map<String, dynamic>>('/v1/me/inbox/address/regenerate');
    return response.data!['address'] as String;
  });

  /// Enregistre la fiche vérifiée par l'utilisateur. Renvoie l'email à jour.
  Future<InboundEmail> confirmFiche(String emailId, Map<String, dynamic> fields) => _call(() async {
    final response = await _api.dio.put<Map<String, dynamic>>(
      '/v1/me/inbox/emails/$emailId/fiche',
      data: {'fields': fields},
    );
    return InboundEmail.fromJson(response.data!);
  });

  Future<void> deleteEmail(String id) => _call(() async {
    await _api.dio.delete<void>('/v1/me/inbox/emails/$id');
  });

  Future<T> _call<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}
