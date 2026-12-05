/// Champ date (et éventuellement heure), choisie au calendrier : pas de
/// format à taper, donc pas d'erreur de saisie possible. Utilisé par la fiche
/// à vérifier et par le formulaire d'un trajet.
library;

import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/generated/app_localizations.dart';

class DateField extends StatelessWidget {
  const DateField({
    required this.label,
    required this.value,
    required this.withTime,
    required this.locale,
    required this.onChanged,
    super.key,
  });

  final String label;
  final DateTime? value;
  final bool withTime;
  final String locale;
  final ValueChanged<DateTime?> onChanged;

  Future<void> _pick(BuildContext context) async {
    final current = value ?? DateTime.now();
    final day = await showDatePicker(
      context: context,
      initialDate: current,
      firstDate: DateTime(current.year - 2),
      lastDate: DateTime(current.year + 2),
    );
    if (day == null || !context.mounted) return;
    if (!withTime) return onChanged(day);
    final time = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(current));
    onChanged(DateTime(day.year, day.month, day.day, time?.hour ?? 0, time?.minute ?? 0));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final format = withTime ? DateFormat.yMMMd(locale).add_Hm() : DateFormat.yMMMd(locale);
    return InkWell(
      onTap: () => _pick(context),
      child: InputDecorator(
        decoration: InputDecoration(
          labelText: label,
          suffixIcon: value == null
              ? const Icon(Icons.calendar_today_outlined)
              : IconButton(tooltip: l10n.ficheClear, icon: const Icon(Icons.clear), onPressed: () => onChanged(null)),
        ),
        child: Text(value == null ? '—' : format.format(value!)),
      ),
    );
  }
}
