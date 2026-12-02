import 'package:material_ui/material_ui.dart';

/// Affiché quelques instants au lancement, pendant la vérification des jetons.
class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) => const Scaffold(body: Center(child: CircularProgressIndicator()));
}
