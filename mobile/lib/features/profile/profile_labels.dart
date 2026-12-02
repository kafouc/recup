/// Texte affiché pour chaque valeur technique ("etudiant" -> "Études").
///
/// L'API manipule des codes stables ; l'app les traduit au dernier moment.
library;

import '../../l10n/generated/app_localizations.dart';

String nationalityLabel(AppLocalizations l10n, String value) => switch (value) {
  'fr' => l10n.nationalityFr,
  'eee_suisse' => l10n.nationalityEee,
  _ => l10n.nationalityOther,
};

String activityLabel(AppLocalizations l10n, String value) => switch (value) {
  'etudiant' => l10n.activityEtudiant,
  'alternant' => l10n.activityAlternant,
  'salarie' => l10n.activitySalarie,
  'independant' => l10n.activityIndependant,
  _ => l10n.activitySansEmploi,
};

String studyLevelLabel(AppLocalizations l10n, String value) => switch (value) {
  'bts_1' => l10n.studyLevelBts1,
  'bts_2' => l10n.studyLevelBts2,
  'but_1' => l10n.studyLevelBut1,
  'but_2' => l10n.studyLevelBut2,
  'but_3' => l10n.studyLevelBut3,
  'licence_1' => l10n.studyLevelLicence1,
  'licence_2' => l10n.studyLevelLicence2,
  'licence_3' => l10n.studyLevelLicence3,
  'master_1' => l10n.studyLevelMaster1,
  'master_2' => l10n.studyLevelMaster2,
  'doctorat' => l10n.studyLevelDoctorat,
  _ => l10n.studyLevelAutre,
};

String schoolStatusLabel(AppLocalizations l10n, String value) => switch (value) {
  'public' => l10n.schoolStatusPublic,
  'prive_sous_contrat' => l10n.schoolStatusPriveSousContrat,
  _ => l10n.schoolStatusPriveHorsContrat,
};

String housingLabel(AppLocalizations l10n, String value) => switch (value) {
  'locataire_vide' => l10n.housingLocataireVide,
  'locataire_meuble' => l10n.housingLocataireMeuble,
  'colocation' => l10n.housingColocation,
  'residence_crous' => l10n.housingResidenceCrous,
  'foyer' => l10n.housingFoyer,
  'heberge_gratuitement' => l10n.housingHebergeGratuitement,
  _ => l10n.housingProprietaire,
};
