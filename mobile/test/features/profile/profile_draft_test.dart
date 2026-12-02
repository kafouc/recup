import 'package:flutter_test/flutter_test.dart';
import 'package:recup/features/profile/profile_draft.dart';

ProfileDraft _salaried() => ProfileDraft()
  ..birthYear = 2003
  ..birthMonth = 1
  ..nationality = 'fr'
  ..activity = 'salarie'
  ..monthlyNetIncomeCents = 80000
  ..housing = 'locataire_vide'
  ..rentCents = 55000
  ..postalCode = '95000'
  ..communeCode = '95127';

void main() {
  test('les questions s\'adaptent aux réponses', () {
    final draft = _salaried();
    expect(draft.steps, isNot(contains(ProfileStep.studies)));
    expect(draft.steps, isNot(contains(ProfileStep.parents)));

    draft.activity = 'alternant';
    expect(draft.steps, contains(ProfileStep.studies));
    expect(draft.steps, isNot(contains(ProfileStep.parents)));

    draft.activity = 'etudiant';
    expect(draft.steps.last, ProfileStep.parents);
  });

  test('âge minimum de 18 ans', () {
    final draft = ProfileDraft()
      ..birthYear = 2008
      ..birthMonth = 12;
    expect(draft.ageAt(DateTime(2026, 12, 2)), 18);
    expect(draft.isComplete(ProfileStep.birth, today: DateTime(2026, 12, 2)), isTrue);
    draft.birthYear = 2009;
    expect(draft.isComplete(ProfileStep.birth, today: DateTime(2026, 12, 2)), isFalse);
  });

  test('nationalité étrangère : durée du titre de séjour obligatoire', () {
    final draft = _salaried()..nationality = 'autre';
    expect(draft.isComplete(ProfileStep.nationality), isFalse);
    draft.residencePermitYears = 3;
    expect(draft.isComplete(ProfileStep.nationality), isTrue);
  });

  test('loyer demandé seulement aux locataires', () {
    final draft = _salaried()..rentCents = null;
    expect(draft.isComplete(ProfileStep.housing), isFalse);
    draft.housing = 'heberge_gratuitement';
    expect(draft.isComplete(ProfileStep.housing), isTrue);
    expect(draft.toJson(), isNot(contains('rent_cents')));
  });

  test('toJson produit le format de l\'API', () {
    expect(_salaried().toJson(), {
      'birth_month': '2003-01-01',
      'nationality': 'fr',
      'activity': 'salarie',
      'monthly_net_income_cents': 80000,
      'couple': false,
      'children_count': 0,
      'housing': 'locataire_vide',
      'rent_cents': 55000,
      'postal_code': '95000',
      'commune_code': '95127',
    });
  });

  test('étudiant : champs des parents envoyés, même vides ("je ne sais pas")', () {
    final draft = _salaried()
      ..activity = 'etudiant'
      ..studyLevel = 'licence_2'
      ..schoolStatus = 'public';
    final json = draft.toJson();
    expect(json['study_level'], 'licence_2');
    expect(json.containsKey('parents_annual_income_euros'), isTrue);
    expect(json['parents_annual_income_euros'], isNull);
  });

  test('fromJson relit un profil enregistré', () {
    final json = {..._salaried().toJson(), 'updated_at': '2026-12-02T10:00:00+00:00'};
    final draft = ProfileDraft.fromJson(json);
    expect(draft.toJson(), _salaried().toJson());
  });
}
