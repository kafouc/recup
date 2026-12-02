import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../l10n/generated/app_localizations.dart';
import 'router.dart';
import 'theme.dart';

class RecupApp extends ConsumerWidget {
  const RecupApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return MaterialApp.router(
      onGenerateTitle: (context) => AppLocalizations.of(context).appName,
      theme: buildTheme(Brightness.light),
      darkTheme: buildTheme(Brightness.dark),
      routerConfig: ref.watch(routerProvider),
      // Langue : celle du téléphone si on la propose (fr, en), sinon le français.
      // Nos textes + ceux des widgets Material et Cupertino (boutons
      // "Annuler", sélecteur de date...).
      //
      // Attention : depuis Flutter 3.47, Material vit dans le paquet
      // `material_ui`. La liste générée `AppLocalizations.localizationsDelegates`
      // pointe encore vers les anciennes classes de `flutter_localizations` :
      // avec elle, les champs de texte plantent dans toute langue autre que
      // l'anglais. On utilise donc celle de `material_ui`.
      localizationsDelegates: const [AppLocalizations.delegate, ...GlobalMaterialLocalizations.delegates],
      supportedLocales: AppLocalizations.supportedLocales,
      debugShowCheckedModeBanner: false,
    );
  }
}
