/// Petits composants de formulaire réutilisés par le questionnaire.
library;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// Liste de choix exclusifs (un seul sélectionné), en grandes lignes faciles
/// à toucher. `selected: true` est annoncé par les lecteurs d'écran.
class ChoiceList extends StatelessWidget {
  const ChoiceList({
    required this.values,
    required this.selected,
    required this.label,
    required this.onChanged,
    super.key,
  });

  final List<String> values;
  final String? selected;
  final String Function(String value) label;
  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        for (final value in values)
          ListTile(
            key: Key('choice-$value'),
            selected: value == selected,
            leading: Icon(value == selected ? Icons.radio_button_checked : Icons.radio_button_unchecked),
            title: Text(label(value)),
            onTap: () => onChanged(value),
          ),
      ],
    );
  }
}

/// Champ qui n'accepte que des chiffres, renvoyé tel quel en texte.
///
/// Sert au code postal : "01400" doit garder son zéro, ce n'est pas un nombre.
///
/// Il garde son propre `TextEditingController` : sans lui, chaque
/// reconstruction de l'écran remettrait le texte à zéro et le curseur au
/// début.
class DigitsField extends StatefulWidget {
  const DigitsField({
    required this.label,
    required this.initialText,
    required this.onChanged,
    this.suffix,
    this.helper,
    this.maxLength = 7,
    super.key,
  });

  final String label;
  final String? initialText;
  final ValueChanged<String> onChanged;
  final String? suffix;
  final String? helper;
  final int maxLength;

  @override
  State<DigitsField> createState() => _DigitsFieldState();
}

class _DigitsFieldState extends State<DigitsField> {
  late final _controller = TextEditingController(text: widget.initialText ?? '');

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: _controller,
      keyboardType: TextInputType.number,
      // Chiffres uniquement : impossible de taper "12,5" ou "-3".
      inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(widget.maxLength)],
      decoration: InputDecoration(
        labelText: widget.label,
        suffixText: widget.suffix,
        helperText: widget.helper,
        helperMaxLines: 3,
        border: const OutlineInputBorder(),
      ),
      onChanged: widget.onChanged,
    );
  }
}

/// Champ pour un nombre entier positif (années, km...) ; `null` si vide.
class IntField extends StatelessWidget {
  const IntField({
    required this.label,
    required this.value,
    required this.onChanged,
    this.suffix,
    this.helper,
    this.maxLength = 7,
    super.key,
  });

  final String label;
  final int? value;
  final ValueChanged<int?> onChanged;
  final String? suffix;
  final String? helper;
  final int maxLength;

  @override
  Widget build(BuildContext context) {
    return DigitsField(
      label: label,
      initialText: value?.toString(),
      suffix: suffix,
      helper: helper,
      maxLength: maxLength,
      onChanged: (text) => onChanged(int.tryParse(text)),
    );
  }
}

/// Montant en euros entiers saisi par l'utilisateur, renvoyé en centimes.
class EuroField extends StatelessWidget {
  const EuroField({required this.label, required this.cents, required this.onChanged, this.helper, super.key});

  final String label;
  final int? cents;
  final ValueChanged<int?> onChanged;
  final String? helper;

  @override
  Widget build(BuildContext context) {
    return IntField(
      label: label,
      value: cents == null ? null : cents! ~/ 100,
      suffix: '€',
      helper: helper,
      maxLength: 6,
      onChanged: (euros) => onChanged(euros == null ? null : euros * 100),
    );
  }
}
