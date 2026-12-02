import 'package:material_ui/material_ui.dart';

import '../../l10n/generated/app_localizations.dart';

/// Onglet Opportunités : une carte par aide ou remboursement (étape 2).
class OpportunitiesScreen extends StatelessWidget {
  const OpportunitiesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.tabOpportunities)),
      body: Center(child: Text(l10n.comingSoonOpportunities, textAlign: TextAlign.center)),
    );
  }
}
