/// Navigation de l'app (go_router).
///
/// Chaque écran a une adresse, comme un site web : `/connexion`, `/`,
/// `/opportunites`... C'est ce qui permettra plus tard d'ouvrir directement
/// le bon écran depuis une notification ("argent reçu" -> `/suivi`).
///
/// La fonction `redirect` est le "videur" : elle est appelée à chaque
/// changement d'écran ET à chaque changement de l'état de connexion.
/// - connexion en cours de vérification -> écran de démarrage ;
/// - pas connecté -> pages de connexion uniquement ;
/// - connecté -> jamais les pages de connexion ;
/// - connecté sans profil -> questionnaire d'abord (étape 1).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../core/auth/auth_controller.dart';
import '../core/auth/auth_repository.dart';
import '../features/aids/results_screen.dart';
import '../features/auth/code_screen.dart';
import '../features/auth/email_screen.dart';
import '../features/home/cases_screen.dart';
import '../features/home/home_screen.dart';
import '../features/home/home_shell.dart';
import '../features/home/opportunities_screen.dart';
import '../features/home/splash_screen.dart';
import '../features/inbox/fiche_screen.dart';
import '../features/inbox/inbox_screen.dart';
import '../features/profile/onboarding_screen.dart';
import '../features/trains/trip_form_screen.dart';
import '../features/trains/trip_screen.dart';

abstract final class Routes {
  static const splash = '/demarrage';
  static const login = '/connexion';
  static const loginCode = '/connexion/code';
  static const home = '/';
  static const opportunities = '/opportunites';
  static const cases = '/suivi';
  static const onboarding = '/profil';
  static const aidsResults = '/aides';
  static const inbox = '/emails';

  /// Vérifier la fiche d'un email : `/emails/fiche/<id>`.
  static String inboxFiche(String emailId) => '$inbox/fiche/$emailId';

  /// Trains en retard (étape 5) : ajouter un trajet, voir un trajet, le compléter.
  static const tripNew = '/trains/nouveau';
  static String trip(String id) => '/trains/$id';
  static String tripEdit(String id) => '/trains/$id/modifier';
}

final routerProvider = Provider<GoRouter>((ref) {
  // go_router a besoin d'un `Listenable` pour savoir quand relancer
  // `redirect`. On le "branche" sur le provider de connexion.
  final authChanges = ValueNotifier<AsyncValue<User?>>(const AsyncLoading());
  ref.listen(authControllerProvider, (_, next) => authChanges.value = next, fireImmediately: true);
  ref.onDispose(authChanges.dispose);

  return GoRouter(
    initialLocation: Routes.splash,
    refreshListenable: authChanges,
    redirect: (context, state) {
      final auth = authChanges.value;
      final location = state.matchedLocation;
      final onLoginPages = location.startsWith(Routes.login);

      if (auth.isLoading && !auth.hasValue) return Routes.splash;
      final user = auth.value;
      if (user == null) return onLoginPages ? null : Routes.login;
      // Tant que le questionnaire n'est pas rempli, on ne peut aller que là.
      if (!user.hasProfile) return location == Routes.onboarding ? null : Routes.onboarding;
      if (onLoginPages || location == Routes.splash) return Routes.home;
      return null;
    },
    routes: [
      GoRoute(path: Routes.splash, builder: (_, _) => const SplashScreen()),
      GoRoute(
        path: Routes.login,
        builder: (_, _) => const EmailScreen(),
        routes: [
          GoRoute(
            path: 'code',
            // L'email saisi à l'écran précédent est passé dans `extra`. S'il
            // manque (lien direct, app restaurée par le système), on revient
            // à la saisie de l'email au lieu de planter.
            redirect: (_, state) => state.extra is String ? null : Routes.login,
            builder: (_, state) => CodeScreen(email: state.extra! as String),
          ),
        ],
      ),
      // Questionnaire et résultats : plein écran, sans la barre d'onglets.
      GoRoute(path: Routes.onboarding, builder: (_, _) => const OnboardingScreen()),
      GoRoute(path: Routes.aidsResults, builder: (_, _) => const ResultsScreen()),
      // Ouvert par-dessus l'onglet Opportunités (context.push) : la flèche
      // retour y ramène.
      GoRoute(
        path: Routes.inbox,
        builder: (_, _) => const InboxScreen(),
        routes: [
          GoRoute(
            path: 'fiche/:id',
            builder: (_, state) => FicheScreen(emailId: state.pathParameters['id']!),
          ),
        ],
      ),
      // Trajets en train : ouverts par-dessus un onglet (context.push).
      // « nouveau » est déclaré avant « :id » pour ne pas être pris pour un id.
      GoRoute(path: Routes.tripNew, builder: (_, _) => const TripFormScreen()),
      GoRoute(
        path: '/trains/:id',
        builder: (_, state) => TripScreen(tripId: state.pathParameters['id']!),
        routes: [
          GoRoute(
            path: 'modifier',
            builder: (_, state) => TripFormScreen(tripId: state.pathParameters['id']),
          ),
        ],
      ),
      // Les 3 onglets. "indexedStack" garde chaque onglet en mémoire : on
      // retrouve sa position de défilement en revenant dessus.
      StatefulShellRoute.indexedStack(
        builder: (_, _, shell) => HomeShell(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [GoRoute(path: Routes.home, builder: (_, _) => const HomeScreen())],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: Routes.opportunities, builder: (_, _) => const OpportunitiesScreen())],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: Routes.cases, builder: (_, _) => const CasesScreen())],
          ),
        ],
      ),
    ],
  );
});
