/// Trajets en train et demandes d'indemnisation (étape 5), côté app.
///
/// Le serveur calcule ce que la compagnie doit (règles écrites à la main,
/// `backend/src/recup/trains/rules.py`) ; l'app ne fait qu'afficher. Les
/// montants circulent en centimes (entiers).
library;

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../../core/auth/auth_controller.dart';

DateTime? _date(Object? value) => value == null ? null : DateTime.parse(value as String);

/// Ce que dit la règle pour un trajet.
class Compensation {
  const Compensation({
    required this.scheme,
    required this.status,
    required this.reliability,
    this.percent,
    this.amountCents,
    this.payment,
    this.missing = const [],
    this.deadline,
    this.belowMinimum = false,
    this.nextBandMinutes,
    this.infoUrl,
  });

  factory Compensation.fromJson(Map<String, dynamic> json) => Compensation(
    scheme: json['scheme'] as String,
    status: json['status'] as String,
    reliability: json['reliability'] as String,
    percent: json['percent'] as int?,
    amountCents: json['amount_cents'] as int?,
    payment: json['payment'] as String?,
    missing: (json['missing'] as List<dynamic>? ?? const []).cast<String>(),
    deadline: _date(json['deadline']),
    belowMinimum: json['below_minimum'] as bool? ?? false,
    nextBandMinutes: json['next_band_minutes'] as int?,
    infoUrl: json['info_url'] as String?,
  );

  /// g30, ouigo, europe, ter, inconnu.
  final String scheme;

  /// a_reclamer, automatique, pas_de_droit, a_completer, a_verifier, delai_depasse.
  final String status;

  /// calcule, probable, a_saisir.
  final String reliability;
  final int? percent;
  final int? amountCents;

  /// bon, au_choix, inconnu.
  final String? payment;

  /// carrier, delay, price.
  final List<String> missing;
  final DateTime? deadline;
  final bool belowMinimum;
  final int? nextBandMinutes;
  final String? infoUrl;
}

/// La demande, telle que l'utilisateur nous la décrit.
class TrainClaim {
  const TrainClaim({
    required this.status,
    this.expectedCents,
    this.receivedCents,
    this.sentAt,
    this.answeredAt,
    this.paidAt,
  });

  factory TrainClaim.fromJson(Map<String, dynamic> json) => TrainClaim(
    status: json['status'] as String,
    expectedCents: json['expected_cents'] as int?,
    receivedCents: json['received_cents'] as int?,
    sentAt: _date(json['sent_at']),
    answeredAt: _date(json['answered_at']),
    paidAt: _date(json['paid_at']),
  );

  /// envoyee, reponse_recue, argent_verse, refusee.
  final String status;
  final int? expectedCents;
  final int? receivedCents;
  final DateTime? sentAt;
  final DateTime? answeredAt;
  final DateTime? paidAt;
}

class Trip {
  const Trip({
    required this.id,
    required this.source,
    required this.compensation,
    this.carrier,
    this.trainNumber,
    this.origin,
    this.destination,
    this.departure,
    this.arrival,
    this.bookingReference,
    this.travelDate,
    this.priceCents,
    this.priceSource,
    this.delayMinutes,
    this.delaySource,
    this.cancelled = false,
    this.claim,
  });

  factory Trip.fromJson(Map<String, dynamic> json) => Trip(
    id: json['id'] as String,
    source: json['source'] as String,
    carrier: json['carrier'] as String?,
    trainNumber: json['train_number'] as String?,
    origin: json['origin'] as String?,
    destination: json['destination'] as String?,
    // Heures écrites sur le billet (heure locale, sans fuseau).
    departure: _date(json['departure']),
    arrival: _date(json['arrival']),
    bookingReference: json['booking_reference'] as String?,
    travelDate: _date(json['travel_date']),
    priceCents: json['price_cents'] as int?,
    priceSource: json['price_source'] as String?,
    delayMinutes: json['delay_minutes'] as int?,
    delaySource: json['delay_source'] as String?,
    cancelled: json['cancelled'] as bool? ?? false,
    compensation: Compensation.fromJson(json['compensation'] as Map<String, dynamic>),
    claim: json['claim'] == null ? null : TrainClaim.fromJson(json['claim'] as Map<String, dynamic>),
  );

  final String id;

  /// reservation, avis_retard, saisie.
  final String source;
  final String? carrier;
  final String? trainNumber;
  final String? origin;
  final String? destination;
  final DateTime? departure;
  final DateTime? arrival;
  final String? bookingReference;
  final DateTime? travelDate;
  final int? priceCents;
  final String? priceSource;
  final int? delayMinutes;
  final String? delaySource;
  final bool cancelled;
  final Compensation compensation;
  final TrainClaim? claim;

  /// « TGV INOUI 6611 », ou ce qu'on en sait.
  String get trainLabel => [carrier, trainNumber].whereType<String>().join(' ');

  /// Ce qui est encore attendu de la compagnie (0 si inconnu, versé ou refusé).
  int get pendingCents {
    if (claim?.status == 'argent_verse' || claim?.status == 'refusee') return 0;
    if (claim == null && !const {'a_reclamer', 'automatique'}.contains(compensation.status)) return 0;
    return compensation.amountCents ?? 0;
  }
}

class Trains {
  const Trains({
    required this.trips,
    required this.pendingCents,
    required this.recoveredCents,
    required this.rulesReviewedOn,
  });

  factory Trains.fromJson(Map<String, dynamic> json) => Trains(
    trips: (json['trips'] as List<dynamic>).map((e) => Trip.fromJson(e as Map<String, dynamic>)).toList(),
    pendingCents: json['pending_cents'] as int,
    recoveredCents: json['recovered_cents'] as int,
    rulesReviewedOn: DateTime.parse(json['rules_reviewed_on'] as String),
  );

  final List<Trip> trips;

  /// Montants calculés encore à recevoir.
  final int pendingCents;

  /// Argent versé (déclaré par l'utilisateur).
  final int recoveredCents;
  final DateTime rulesReviewedOn;

  /// Les trajets dont la demande est suivie (onglet Suivi).
  List<Trip> get claims => trips.where((t) => t.claim != null).toList();
}

/// Date et heure telles qu'écrites sur le billet, sans fuseau : "2026-12-12T10:12:00".
String localIso(DateTime value) {
  String two(int n) => n.toString().padLeft(2, '0');
  return '${value.year}-${two(value.month)}-${two(value.day)}T${two(value.hour)}:${two(value.minute)}:00';
}

final trainsRepositoryProvider = Provider<TrainsRepository>((ref) => TrainsRepository(ref.watch(apiClientProvider)));

/// Les trajets de l'utilisateur connecté. Après une action, on fait
/// `ref.invalidate(trainsProvider)` pour recharger.
final trainsProvider = FutureProvider<Trains?>((ref) async {
  final user = await ref.watch(authControllerProvider.selectAsync((user) => user?.id));
  if (user == null) return null;
  return ref.watch(trainsRepositoryProvider).list();
});

class TrainsRepository {
  TrainsRepository(this._api);

  final ApiClient _api;

  Future<Trains> list() => _call(() async {
    final response = await _api.dio.get<Map<String, dynamic>>('/v1/me/trains');
    return Trains.fromJson(response.data!);
  });

  /// Trajet saisi à la main. [fields] : carrier, train_number, origin,
  /// destination, departure, booking_reference, price_cents, delay_minutes, cancelled.
  Future<Trip> create(Map<String, dynamic> fields) => _call(() async {
    final response = await _api.dio.post<Map<String, dynamic>>('/v1/me/trains', data: fields);
    return Trip.fromJson(response.data!);
  });

  /// Seuls les champs présents dans [fields] changent.
  Future<Trip> update(String id, Map<String, dynamic> fields) => _call(() async {
    final response = await _api.dio.patch<Map<String, dynamic>>('/v1/me/trains/$id', data: fields);
    return Trip.fromJson(response.data!);
  });

  Future<void> delete(String id) => _call(() async {
    await _api.dio.delete<void>('/v1/me/trains/$id');
  });

  /// envoyee, reponse_recue, argent_verse (avec [receivedCents]), refusee.
  Future<Trip> setClaim(String id, String status, {int? receivedCents}) => _call(() async {
    final response = await _api.dio.put<Map<String, dynamic>>(
      '/v1/me/trains/$id/claim',
      data: {'status': status, 'received_cents': ?receivedCents},
    );
    return Trip.fromJson(response.data!);
  });

  /// Annule le suivi (demande notée par erreur).
  Future<Trip> clearClaim(String id) => _call(() async {
    final response = await _api.dio.delete<Map<String, dynamic>>('/v1/me/trains/$id/claim');
    return Trip.fromJson(response.data!);
  });

  Future<T> _call<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}
