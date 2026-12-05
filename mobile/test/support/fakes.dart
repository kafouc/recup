/// Fausses versions des "repositories", partagées par les tests de widgets.
/// Elles remplacent l'API : aucun réseau pendant les tests.
library;

import 'package:recup/core/api/api_exception.dart';
import 'package:recup/core/auth/auth_repository.dart';
import 'package:recup/features/aids/aids_repository.dart';
import 'package:recup/features/inbox/inbox_repository.dart';
import 'package:recup/features/profile/profile_draft.dart';
import 'package:recup/features/profile/profile_repository.dart';
import 'package:recup/features/trains/trains_repository.dart';

const userWithProfile = User(id: 'u1', email: 'jean@example.com', locale: 'fr', countryCode: 'FR', hasProfile: true);

class FakeAuthRepository implements AuthRepository {
  FakeAuthRepository({this.userAfterLogin = userWithProfile});

  User? signedIn;
  final User userAfterLogin;
  final List<String> requestedCodes = [];

  @override
  Future<void> requestCode(String email) async => requestedCodes.add(email);

  @override
  Future<LoginResult> verifyCode(String email, String code, {String? deviceLabel}) async {
    if (code != '123456') throw const ApiException(ApiException.invalidCode, statusCode: 400);
    signedIn = userAfterLogin;
    return LoginResult(user: userAfterLogin, isNewUser: !userAfterLogin.hasProfile);
  }

  @override
  Future<User?> currentUser() async => signedIn;

  @override
  Future<void> logout() async => signedIn = null;
}

class FakeProfileRepository implements ProfileRepository {
  ProfileDraft? saved;
  Map<String, dynamic>? savedJson;
  List<Commune> communesToReturn = const [Commune(code: '95127', name: 'Cergy')];

  @override
  Future<ProfileDraft?> load() async => saved;

  @override
  Future<void> save(ProfileDraft draft) async {
    saved = draft;
    savedJson = draft.toJson();
  }

  @override
  Future<List<Commune>> communes(String postalCode) async => communesToReturn;
}

AidSimulation sampleSimulation() => AidSimulation(
  simulatedAt: DateTime(2026, 12, 2),
  rulesReviewedOn: DateTime(2026, 12, 2),
  engineVersion: 'openfisca-france 177.1.6',
  totalMonthlyCents: 56_532,
  totalYearlyCents: 56_532 * 12,
  aids: const [
    Aid(
      id: 'aide_logement',
      name: 'Aide au logement (APL ou ALS)',
      description: 'Aide de la CAF pour payer ton loyer.',
      reliability: 'calcule',
      monthlyCents: 23_000,
      yearlyCents: 23_000 * 12,
      explanation: 'Estimation.',
      infoUrl: 'https://www.service-public.fr',
      applyUrl: 'https://www.caf.fr',
    ),
    Aid(
      id: 'ppa',
      name: "Prime d'activité",
      description: 'Complément de revenus.',
      reliability: 'calcule',
      monthlyCents: 33_532,
      yearlyCents: 33_532 * 12,
      explanation: 'Estimation.',
      infoUrl: 'https://www.service-public.fr',
      applyUrl: 'https://www.caf.fr',
    ),
  ],
);

class FakeAidsRepository implements AidsRepository {
  AidSimulation? latestSimulation;
  int simulateCalls = 0;
  Object? simulateError;

  @override
  Future<AidSimulation> simulate() async {
    simulateCalls++;
    if (simulateError != null) throw simulateError!;
    return latestSimulation = sampleSimulation();
  }

  @override
  Future<AidSimulation?> latest() async => latestSimulation;
}

/// Fausse boîte de réception : garde tout en mémoire.
class FakeInboxRepository implements InboxRepository {
  bool consent = false;
  String address = 'recup.test+abcdefghjk@gmail.com';
  List<InboundEmail> emails = [];
  Object? grantError;
  int regenerations = 0;

  @override
  Future<bool> hasConsent() async => consent;

  @override
  Future<void> grantConsent() async {
    if (grantError != null) throw grantError!;
    consent = true;
  }

  @override
  Future<void> revokeConsent() async {
    consent = false;
    emails = [];
  }

  @override
  Future<Inbox> inbox() async {
    if (!consent) throw const ApiException(ApiException.consentRequired, statusCode: 403);
    return Inbox(address: address, emails: List.of(emails));
  }

  @override
  Future<String> regenerateAddress() async {
    regenerations++;
    return address = 'recup.test+newtoken$regenerations@gmail.com';
  }

  @override
  Future<void> deleteEmail(String id) async => emails.removeWhere((e) => e.id == id);

  /// Dernière fiche validée, par email.
  final Map<String, Map<String, dynamic>> confirmedFiches = {};

  @override
  Future<InboundEmail> confirmFiche(String emailId, Map<String, dynamic> fields) async {
    confirmedFiches[emailId] = fields;
    final index = emails.indexWhere((e) => e.id == emailId);
    final old = emails[index];
    return emails[index] = InboundEmail(
      id: old.id,
      receivedAt: old.receivedAt,
      status: old.status,
      rejectionReason: old.rejectionReason,
      forwardingMode: old.forwardingMode,
      kind: old.kind,
      merchant: old.merchant,
      subject: old.subject,
      confirmationCode: old.confirmationCode,
      extraction: EmailExtraction(
        status: old.extraction?.status ?? 'non_lu',
        fields: fields,
        extractor: old.extraction?.extractor ?? 'utilisateur',
        confirmed: true,
      ),
    );
  }
}

InboundEmail sampleEmail({
  required String id,
  String status = 'analyse',
  String? kind = 'train',
  String? merchant = 'SNCF Connect',
  String? subject = 'Confirmation de votre réservation',
  String? rejectionReason,
  String? confirmationCode,
  EmailExtraction? extraction,
}) => InboundEmail(
  id: id,
  receivedAt: DateTime(2026, 12, 2, 10, 30),
  status: status,
  rejectionReason: rejectionReason,
  forwardingMode: status == 'refuse' ? null : 'manuel',
  kind: kind,
  merchant: merchant,
  subject: subject,
  confirmationCode: confirmationCode,
  extraction: extraction,
);

Trip sampleTrip({
  String id = 't1',
  String? carrier = 'TGV INOUI',
  String? trainNumber = '6611',
  String? bookingReference = 'QXZ7KL',
  int? priceCents = 8000,
  int? delayMinutes = 75,
  Compensation compensation = const Compensation(
    scheme: 'g30',
    status: 'a_reclamer',
    reliability: 'calcule',
    percent: 25,
    amountCents: 2000,
    payment: 'au_choix',
    infoUrl: 'https://www.sncf-voyageurs.com/',
  ),
  TrainClaim? claim,
}) => Trip(
  id: id,
  source: 'reservation',
  carrier: carrier,
  trainNumber: trainNumber,
  origin: 'Paris Gare de Lyon',
  destination: 'Lyon Part-Dieu',
  departure: DateTime(2026, 12, 12, 10, 12),
  arrival: DateTime(2026, 12, 12, 12, 8),
  bookingReference: bookingReference,
  travelDate: DateTime(2026, 12, 12),
  priceCents: priceCents,
  priceSource: priceCents == null ? null : 'reservation',
  delayMinutes: delayMinutes,
  delaySource: delayMinutes == null ? null : 'avis_transporteur',
  compensation: compensation,
  claim: claim,
);

/// Faux serveur des trajets : les montants ne sont pas recalculés (c'est le
/// travail du serveur) ; un test choisit la [Compensation] renvoyée après
/// une modification avec [compensationAfterUpdate].
class FakeTrainsRepository implements TrainsRepository {
  List<Trip> trips = [];
  final List<Map<String, dynamic>> created = [];
  final List<(String, Map<String, dynamic>)> updates = [];
  final List<(String, String, int?)> claims = [];
  Compensation? compensationAfterUpdate;

  Trip _replace(Trip old, {Compensation? compensation, TrainClaim? claim, bool clearClaim = false}) {
    final trip = Trip(
      id: old.id,
      source: old.source,
      carrier: old.carrier,
      trainNumber: old.trainNumber,
      origin: old.origin,
      destination: old.destination,
      departure: old.departure,
      arrival: old.arrival,
      bookingReference: old.bookingReference,
      travelDate: old.travelDate,
      priceCents: old.priceCents,
      priceSource: old.priceSource,
      delayMinutes: old.delayMinutes,
      delaySource: old.delaySource,
      cancelled: old.cancelled,
      compensation: compensation ?? old.compensation,
      claim: clearClaim ? null : claim ?? old.claim,
    );
    trips[trips.indexWhere((t) => t.id == old.id)] = trip;
    return trip;
  }

  @override
  Future<Trains> list() async => Trains(
    trips: List.of(trips),
    pendingCents: trips.fold(0, (sum, t) => sum + t.pendingCents),
    recoveredCents: trips.fold(0, (sum, t) => sum + (t.claim?.status == 'argent_verse' ? t.claim!.receivedCents! : 0)),
    rulesReviewedOn: DateTime(2026, 12, 5),
  );

  @override
  Future<Trip> create(Map<String, dynamic> fields) async {
    created.add(fields);
    final trip = Trip(
      id: 'new${created.length}',
      source: 'saisie',
      carrier: fields['carrier'] as String?,
      trainNumber: fields['train_number'] as String?,
      departure: DateTime.parse(fields['departure'] as String),
      travelDate: DateTime.parse(fields['departure'] as String),
      compensation: const Compensation(
        scheme: 'g30',
        status: 'a_completer',
        reliability: 'a_saisir',
        missing: ['delay', 'price'],
      ),
    );
    trips.add(trip);
    return trip;
  }

  @override
  Future<Trip> update(String id, Map<String, dynamic> fields) async {
    updates.add((id, fields));
    return _replace(trips.firstWhere((t) => t.id == id), compensation: compensationAfterUpdate);
  }

  @override
  Future<void> delete(String id) async => trips.removeWhere((t) => t.id == id);

  @override
  Future<Trip> setClaim(String id, String status, {int? receivedCents}) async {
    claims.add((id, status, receivedCents));
    final old = trips.firstWhere((t) => t.id == id);
    final now = DateTime(2026, 12, 20);
    return _replace(
      old,
      claim: TrainClaim(
        status: status,
        expectedCents: old.compensation.amountCents,
        receivedCents: receivedCents,
        sentAt: old.claim?.sentAt ?? now,
        answeredAt: status == 'envoyee' ? null : now,
        paidAt: status == 'argent_verse' ? now : null,
      ),
    );
  }

  @override
  Future<Trip> clearClaim(String id) async => _replace(trips.firstWhere((t) => t.id == id), clearClaim: true);
}
