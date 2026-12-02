/// Le questionnaire : une question par écran, avec une barre de progression.
///
/// Pourquoi une question par écran ? Sur téléphone, un long formulaire
/// décourage ; des petites étapes avec « Question 3 sur 8 » se remplissent
/// bien mieux. Les étapes inutiles (niveau d'études pour un salarié, loyer
/// pour un propriétaire...) sont sautées : voir `ProfileDraft.steps`.
///
/// À la fin : enregistrement du profil, calcul des aides, puis écran des
/// résultats. Le même écran sert à **modifier** le profil plus tard (il se
/// pré-remplit avec les réponses enregistrées).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../app/router.dart';
import '../../core/auth/auth_controller.dart';
import '../../l10n/generated/app_localizations.dart';
import '../aids/aids_repository.dart';
import '../auth/error_messages.dart';
import 'form_widgets.dart';
import 'profile_draft.dart';
import 'profile_labels.dart';
import 'profile_repository.dart';

class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key});

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  ProfileDraft? _draft;
  int _index = 0;
  bool _submitting = false;
  Object? _loadError;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final hasProfile = ref.read(authControllerProvider).value?.hasProfile ?? false;
    if (!hasProfile) {
      setState(() => _draft = ProfileDraft());
      return;
    }
    try {
      final saved = await ref.read(profileRepositoryProvider).load();
      if (mounted) setState(() => _draft = saved ?? ProfileDraft());
    } catch (error) {
      if (mounted) setState(() => _loadError = error);
    }
  }

  /// Modifie le brouillon puis redessine l'écran.
  void _update(void Function(ProfileDraft draft) change) => setState(() => change(_draft!));

  Future<void> _submit() async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _submitting = true);
    try {
      await ref.read(profileRepositoryProvider).save(_draft!);
      ref.read(authControllerProvider.notifier).profileSaved();
      await ref.read(aidsRepositoryProvider).simulate();
      ref.invalidate(latestSimulationProvider);
      if (mounted) context.go(Routes.aidsResults);
    } catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(apiErrorMessage(l10n, error))));
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final draft = _draft;

    if (_loadError != null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.onboardingTitle)),
        body: Center(child: Text(apiErrorMessage(l10n, _loadError!))),
      );
    }
    if (draft == null || _submitting) {
      return Scaffold(
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const CircularProgressIndicator(),
              if (_submitting) ...[const SizedBox(height: 16), Text(l10n.calculating)],
            ],
          ),
        ),
      );
    }

    final steps = draft.steps;
    // Si une réponse a retiré des étapes (ex. on passe d'étudiant à salarié),
    // l'index pourrait dépasser : on le ramène dans les limites.
    final index = _index.clamp(0, steps.length - 1);
    final step = steps[index];
    final isLast = index == steps.length - 1;
    final canContinue = draft.isComplete(step);

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.onboardingTitle),
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(4),
          child: LinearProgressIndicator(value: (index + 1) / steps.length),
        ),
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            if (index == 0) ...[Text(l10n.onboardingIntro), const SizedBox(height: 24)],
            Text(l10n.onboardingProgress(index + 1, steps.length), style: Theme.of(context).textTheme.labelLarge),
            const SizedBox(height: 8),
            // La clé change à chaque étape : les champs de l'étape suivante
            // repartent de zéro au lieu de récupérer l'état des précédents.
            KeyedSubtree(key: ValueKey(step), child: _buildStep(context, step, draft)),
          ],
        ),
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 16),
          child: Row(
            children: [
              if (index > 0)
                TextButton(
                  key: const Key('back-button'),
                  onPressed: () => setState(() => _index = index - 1),
                  child: Text(l10n.back),
                ),
              const SizedBox(width: 8),
              // Le thème rend les FilledButton pleine largeur : dans une ligne,
              // il faut lui dire quelle place prendre (Expanded = le reste).
              Expanded(
                child: FilledButton(
                  key: Key(isLast ? 'submit-button' : 'next-button'),
                  onPressed: !canContinue ? null : (isLast ? _submit : () => setState(() => _index = index + 1)),
                  child: Text(isLast ? l10n.seeMyAids : l10n.next),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStep(BuildContext context, ProfileStep step, ProfileDraft draft) {
    final l10n = AppLocalizations.of(context);
    final title = Theme.of(context).textTheme.headlineSmall;
    const gap = SizedBox(height: 16);

    switch (step) {
      case ProfileStep.birth:
        final locale = Localizations.localeOf(context).toString();
        final age = draft.ageAt(DateTime.now());
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.birthQuestion, style: title),
            gap,
            DropdownMenu<int>(
              key: const Key('birth-month'),
              label: Text(l10n.birthMonthLabel),
              initialSelection: draft.birthMonth,
              expandedInsets: EdgeInsets.zero,
              onSelected: (month) => _update((d) => d.birthMonth = month),
              dropdownMenuEntries: [
                for (var month = 1; month <= 12; month++)
                  DropdownMenuEntry(value: month, label: DateFormat.MMMM(locale).format(DateTime(2000, month))),
              ],
            ),
            gap,
            IntField(
              key: const Key('birth-year'),
              label: l10n.birthYearLabel,
              value: draft.birthYear,
              maxLength: 4,
              onChanged: (year) => _update((d) => d.birthYear = year),
            ),
            if (age != null && age < minAge && (draft.birthYear ?? 0) > 1900) ...[
              gap,
              Text(l10n.birthTooYoung, style: TextStyle(color: Theme.of(context).colorScheme.error)),
            ],
          ],
        );

      case ProfileStep.nationality:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.nationalityQuestion, style: title),
            ChoiceList(
              values: nationalities,
              selected: draft.nationality,
              label: (v) => nationalityLabel(l10n, v),
              onChanged: (v) => _update((d) => d.nationality = v),
            ),
            if (draft.nationality != null && draft.nationality != 'fr') ...[
              gap,
              IntField(
                key: const Key('permit-years'),
                label: l10n.permitYearsLabel,
                helper: l10n.permitYearsHelp,
                suffix: l10n.yearsSuffix,
                value: draft.residencePermitYears,
                maxLength: 2,
                onChanged: (v) => _update((d) => d.residencePermitYears = v),
              ),
            ],
          ],
        );

      case ProfileStep.activity:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.activityQuestion, style: title),
            ChoiceList(
              values: activities,
              selected: draft.activity,
              label: (v) => activityLabel(l10n, v),
              onChanged: (v) => _update((d) => d.activity = v),
            ),
          ],
        );

      case ProfileStep.studies:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.studiesQuestion, style: title),
            gap,
            DropdownMenu<String>(
              key: const Key('study-level'),
              label: Text(l10n.studyLevelLabel),
              initialSelection: draft.studyLevel,
              expandedInsets: EdgeInsets.zero,
              onSelected: (v) => _update((d) => d.studyLevel = v),
              dropdownMenuEntries: [
                for (final level in studyLevels) DropdownMenuEntry(value: level, label: studyLevelLabel(l10n, level)),
              ],
            ),
            gap,
            Text(l10n.schoolStatusQuestion),
            ChoiceList(
              values: schoolStatuses,
              selected: draft.schoolStatus,
              label: (v) => schoolStatusLabel(l10n, v),
              onChanged: (v) => _update((d) => d.schoolStatus = v),
            ),
          ],
        );

      case ProfileStep.income:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.incomeQuestion, style: title),
            gap,
            EuroField(
              key: const Key('income'),
              label: l10n.incomeLabel,
              helper: l10n.incomeHelp,
              cents: draft.monthlyNetIncomeCents,
              onChanged: (v) => _update((d) => d.monthlyNetIncomeCents = v),
            ),
          ],
        );

      case ProfileStep.household:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.householdQuestion, style: title),
            SwitchListTile(
              key: const Key('couple'),
              contentPadding: EdgeInsets.zero,
              title: Text(l10n.coupleLabel),
              value: draft.couple,
              onChanged: (v) => _update((d) => d.couple = v),
            ),
            if (draft.couple) ...[
              EuroField(
                key: const Key('partner-income'),
                label: l10n.partnerIncomeLabel,
                cents: draft.partnerMonthlyNetIncomeCents,
                onChanged: (v) => _update((d) => d.partnerMonthlyNetIncomeCents = v),
              ),
              gap,
            ],
            Row(
              children: [
                Expanded(child: Text(l10n.childrenLabel)),
                IconButton(
                  key: const Key('children-minus'),
                  icon: const Icon(Icons.remove_circle_outline),
                  onPressed: draft.childrenCount == 0 ? null : () => _update((d) => d.childrenCount--),
                ),
                Text('${draft.childrenCount}', style: Theme.of(context).textTheme.titleLarge),
                IconButton(
                  key: const Key('children-plus'),
                  icon: const Icon(Icons.add_circle_outline),
                  onPressed: draft.childrenCount >= 15 ? null : () => _update((d) => d.childrenCount++),
                ),
              ],
            ),
          ],
        );

      case ProfileStep.housing:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.housingQuestion, style: title),
            ChoiceList(
              values: housings,
              selected: draft.housing,
              label: (v) => housingLabel(l10n, v),
              onChanged: (v) => _update((d) => d.housing = v),
            ),
            if (draft.paysRent) ...[
              gap,
              EuroField(
                key: const Key('rent'),
                label: l10n.rentLabel,
                helper: draft.housing == 'colocation' ? l10n.rentHelp : null,
                cents: draft.rentCents,
                onChanged: (v) => _update((d) => d.rentCents = v),
              ),
            ],
          ],
        );

      case ProfileStep.commune:
        return _CommuneStep(draft: draft, onChanged: () => setState(() {}));

      case ProfileStep.parents:
        final inconsistent = !draft.isComplete(ProfileStep.parents);
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.parentsQuestion, style: title),
            gap,
            Text(l10n.parentsIntro),
            gap,
            EuroField(
              key: const Key('parents-income'),
              label: l10n.parentsIncomeLabel,
              helper: l10n.parentsIncomeHelp,
              cents: draft.parentsAnnualIncomeEuros == null ? null : draft.parentsAnnualIncomeEuros! * 100,
              onChanged: (cents) => _update((d) => d.parentsAnnualIncomeEuros = cents == null ? null : cents ~/ 100),
            ),
            gap,
            IntField(
              key: const Key('distance'),
              label: l10n.distanceLabel,
              suffix: l10n.kmSuffix,
              value: draft.familyHomeDistanceKm,
              maxLength: 5,
              onChanged: (v) => _update((d) => d.familyHomeDistanceKm = v),
            ),
            gap,
            IntField(
              key: const Key('dependent-children'),
              label: l10n.dependentChildrenLabel,
              value: draft.parentsDependentChildren,
              maxLength: 2,
              onChanged: (v) => _update((d) => d.parentsDependentChildren = v == 0 ? null : v),
            ),
            gap,
            IntField(
              key: const Key('higher-ed-children'),
              label: l10n.higherEdChildrenLabel,
              value: draft.parentsChildrenInHigherEducation,
              maxLength: 2,
              onChanged: (v) => _update((d) => d.parentsChildrenInHigherEducation = v == 0 ? null : v),
            ),
            if (inconsistent) ...[
              gap,
              Text(l10n.parentsInconsistent, style: TextStyle(color: Theme.of(context).colorScheme.error)),
            ],
          ],
        );
    }
  }
}

/// Étape « commune » : code postal, puis choix parmi les communes trouvées.
class _CommuneStep extends ConsumerStatefulWidget {
  const _CommuneStep({required this.draft, required this.onChanged});

  final ProfileDraft draft;
  final VoidCallback onChanged;

  @override
  ConsumerState<_CommuneStep> createState() => _CommuneStepState();
}

class _CommuneStepState extends ConsumerState<_CommuneStep> {
  List<Commune>? _communes;
  bool _loading = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    // Modification d'un profil existant : on recharge la liste pour afficher le choix.
    final postalCode = widget.draft.postalCode;
    if (postalCode != null) _search(postalCode, keepSelection: true);
  }

  Future<void> _search(String postalCode, {bool keepSelection = false}) async {
    setState(() {
      _loading = true;
      _error = null;
      _communes = null;
    });
    try {
      final communes = await ref.read(profileRepositoryProvider).communes(postalCode);
      if (!mounted || widget.draft.postalCode != postalCode) return; // l'utilisateur a retapé entre-temps
      setState(() => _communes = communes);
      // Une seule commune : on la choisit pour l'utilisateur.
      if (communes.length == 1 && !keepSelection) _select(communes.single);
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _select(Commune commune) {
    widget.draft
      ..communeCode = commune.code
      ..communeName = commune.name;
    widget.onChanged();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final communes = _communes;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(l10n.communeQuestion, style: Theme.of(context).textTheme.headlineSmall),
        const SizedBox(height: 8),
        Text(l10n.communeHelp),
        const SizedBox(height: 16),
        DigitsField(
          key: const Key('postal-code'),
          label: l10n.postalCodeLabel,
          initialText: widget.draft.postalCode,
          maxLength: 5,
          onChanged: (text) {
            widget.draft
              ..postalCode = text.length == 5 ? text : null
              ..communeCode = null
              ..communeName = null;
            widget.onChanged();
            if (text.length == 5) _search(text);
          },
        ),
        const SizedBox(height: 16),
        if (_loading) const Center(child: CircularProgressIndicator()),
        if (_error != null) Text(apiErrorMessage(l10n, _error!)),
        if (communes != null && communes.isEmpty) Text(l10n.communeNone),
        if (communes != null && communes.isNotEmpty) ...[
          Text(l10n.communeChoose),
          ChoiceList(
            values: [for (final c in communes) c.code],
            selected: widget.draft.communeCode,
            label: (code) => communes.firstWhere((c) => c.code == code).name,
            onChanged: (code) => setState(() => _select(communes.firstWhere((c) => c.code == code))),
          ),
        ],
      ],
    );
  }
}
