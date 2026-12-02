/// Les réponses au questionnaire, en cours de saisie.
///
/// L'écran du questionnaire modifie ce brouillon champ par champ ; à la fin,
/// [toJson] produit exactement le format attendu par `PUT /v1/me/profile`
/// (voir backend/src/recup/profiles/schemas.py, qui fait foi).
///
/// Les questions sont **conditionnelles** : on ne demande le niveau d'études
/// qu'aux étudiants, le loyer qu'aux locataires, etc. [steps] calcule la
/// liste des étapes à afficher selon les réponses déjà données.
///
/// Montants : l'utilisateur tape des euros entiers ; on stocke et on envoie
/// des **centimes** (entiers), comme partout dans l'app et l'API, pour ne
/// jamais avoir d'arrondi de nombres à virgule.
library;

enum ProfileStep { birth, nationality, activity, studies, income, household, housing, commune, parents }

const activities = ['etudiant', 'alternant', 'salarie', 'independant', 'sans_emploi'];
const nationalities = ['fr', 'eee_suisse', 'autre'];
const housings = [
  'locataire_vide',
  'locataire_meuble',
  'colocation',
  'residence_crous',
  'foyer',
  'heberge_gratuitement',
  'proprietaire',
];
const rentedHousings = {'locataire_vide', 'locataire_meuble', 'colocation', 'residence_crous', 'foyer'};
const studyLevels = [
  'bts_1',
  'bts_2',
  'but_1',
  'but_2',
  'but_3',
  'licence_1',
  'licence_2',
  'licence_3',
  'master_1',
  'master_2',
  'doctorat',
  'autre',
];
const schoolStatuses = ['public', 'prive_sous_contrat', 'prive_hors_contrat'];

/// Même limite que l'API (MIN_AGE dans profiles/schemas.py).
const minAge = 18;

class ProfileDraft {
  int? birthYear;
  int? birthMonth; // 1 à 12
  String? nationality;
  int? residencePermitYears;

  String? activity;
  String? studyLevel;
  String? schoolStatus;
  int? monthlyNetIncomeCents;

  bool couple = false;
  int? partnerMonthlyNetIncomeCents;
  int childrenCount = 0;

  String? housing;
  int? rentCents;
  String? postalCode;
  String? communeCode;
  String? communeName; // affichage seulement, non envoyé

  int? parentsAnnualIncomeEuros; // null = "je ne sais pas"
  int? familyHomeDistanceKm;
  int? parentsDependentChildren;
  int? parentsChildrenInHigherEducation;

  bool get isStudentOrApprentice => activity == 'etudiant' || activity == 'alternant';
  bool get isStudent => activity == 'etudiant';
  bool get paysRent => housing != null && rentedHousings.contains(housing);

  /// Les étapes à afficher, dans l'ordre, selon les réponses actuelles.
  List<ProfileStep> get steps => [
    ProfileStep.birth,
    ProfileStep.nationality,
    ProfileStep.activity,
    if (isStudentOrApprentice) ProfileStep.studies,
    ProfileStep.income,
    ProfileStep.household,
    ProfileStep.housing,
    ProfileStep.commune,
    if (isStudent) ProfileStep.parents,
  ];

  /// Âge en années révolues au 1er du mois de [today].
  int? ageAt(DateTime today) {
    if (birthYear == null || birthMonth == null) return null;
    return today.year - birthYear! - (today.month < birthMonth! ? 1 : 0);
  }

  /// L'étape est-elle complète (bouton « Continuer » actif) ?
  bool isComplete(ProfileStep step, {DateTime? today}) {
    switch (step) {
      case ProfileStep.birth:
        final age = ageAt(today ?? DateTime.now());
        return age != null && age >= minAge;
      case ProfileStep.nationality:
        return nationality != null && (nationality == 'fr' || residencePermitYears != null);
      case ProfileStep.activity:
        return activity != null;
      case ProfileStep.studies:
        return studyLevel != null && schoolStatus != null;
      case ProfileStep.income:
        return monthlyNetIncomeCents != null;
      case ProfileStep.household:
        return !couple || partnerMonthlyNetIncomeCents != null;
      case ProfileStep.housing:
        return housing != null && (!paysRent || rentCents != null);
      case ProfileStep.commune:
        return postalCode != null && communeCode != null;
      case ProfileStep.parents:
        // Tout est facultatif : "je ne sais pas" est une réponse valable.
        return parentsChildrenInHigherEducation == null ||
            parentsDependentChildren == null ||
            parentsChildrenInHigherEducation! <= parentsDependentChildren!;
    }
  }

  Map<String, dynamic> toJson() {
    final month = birthMonth.toString().padLeft(2, '0');
    return {
      'birth_month': '$birthYear-$month-01',
      'nationality': nationality,
      if (nationality != 'fr') 'residence_permit_years': residencePermitYears,
      'activity': activity,
      if (isStudentOrApprentice) ...{'study_level': studyLevel, 'school_status': schoolStatus},
      'monthly_net_income_cents': monthlyNetIncomeCents,
      'couple': couple,
      if (couple) 'partner_monthly_net_income_cents': partnerMonthlyNetIncomeCents,
      'children_count': childrenCount,
      'housing': housing,
      if (paysRent) 'rent_cents': rentCents,
      'postal_code': postalCode,
      'commune_code': communeCode,
      if (isStudent) ...{
        'parents_annual_income_euros': parentsAnnualIncomeEuros,
        'family_home_distance_km': familyHomeDistanceKm,
        'parents_dependent_children': parentsDependentChildren,
        'parents_children_in_higher_education': parentsChildrenInHigherEducation,
      },
    };
  }

  /// Reconstruit un brouillon depuis le profil enregistré (pour le modifier).
  static ProfileDraft fromJson(Map<String, dynamic> json) {
    final birth = DateTime.parse(json['birth_month'] as String);
    return ProfileDraft()
      ..birthYear = birth.year
      ..birthMonth = birth.month
      ..nationality = json['nationality'] as String?
      ..residencePermitYears = json['residence_permit_years'] as int?
      ..activity = json['activity'] as String?
      ..studyLevel = json['study_level'] as String?
      ..schoolStatus = json['school_status'] as String?
      ..monthlyNetIncomeCents = json['monthly_net_income_cents'] as int?
      ..couple = json['couple'] as bool? ?? false
      ..partnerMonthlyNetIncomeCents = json['partner_monthly_net_income_cents'] as int?
      ..childrenCount = json['children_count'] as int? ?? 0
      ..housing = json['housing'] as String?
      ..rentCents = json['rent_cents'] as int?
      ..postalCode = json['postal_code'] as String?
      ..communeCode = json['commune_code'] as String?
      ..parentsAnnualIncomeEuros = json['parents_annual_income_euros'] as int?
      ..familyHomeDistanceKm = json['family_home_distance_km'] as int?
      ..parentsDependentChildren = json['parents_dependent_children'] as int?
      ..parentsChildrenInHigherEducation = json['parents_children_in_higher_education'] as int?;
  }
}
