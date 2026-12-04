/// Les fiches à vérifier, et leur passage JSON <-> formulaire.
///
/// Les champs sont ceux du serveur (backend/src/recup/extraction/schemas.py).
/// Si une fiche change côté serveur, elle change ici aussi.
///
/// Pourquoi un « brouillon » ([FicheDraft]) entre le JSON et l'écran ? Les
/// champs de saisie travaillent avec du texte ("87,40") et des dates sans
/// fuseau ; le serveur attend des nombres (87.4) et des dates ISO
/// ("2026-12-18T10:12:00"). Le brouillon fait la conversion dans les deux
/// sens, et se teste sans écran.
library;

enum FieldType { text, amount, minutes, date, dateTime, flag, choice }

class FieldSpec {
  const FieldSpec(this.key, this.type, {this.choices = const []});

  final String key;
  final FieldType type;
  final List<String> choices; // pour FieldType.choice
}

class FicheSpec {
  const FicheSpec(this.fields, {this.segments = const [], this.hasItems = false});

  final List<FieldSpec> fields;

  /// Sous-fiches répétées (un trajet par train, un vol par ligne).
  final List<FieldSpec> segments;

  /// Liste d'articles (commande) : un par ligne.
  final bool hasItems;

  static const maxSegments = 6;
  static const maxItems = 10;
}

const _text = FieldType.text;

const ficheSpecs = <String, FicheSpec>{
  'train': FicheSpec(
    [FieldSpec('booking_reference', _text), FieldSpec('total_price', FieldType.amount)],
    segments: [
      FieldSpec('carrier', _text),
      FieldSpec('train_number', _text),
      FieldSpec('origin', _text),
      FieldSpec('destination', _text),
      FieldSpec('departure', FieldType.dateTime),
      FieldSpec('arrival', FieldType.dateTime),
    ],
  ),
  'vol': FicheSpec(
    [FieldSpec('booking_reference', _text), FieldSpec('total_price', FieldType.amount)],
    segments: [
      FieldSpec('airline', _text),
      FieldSpec('flight_number', _text),
      FieldSpec('origin_airport', _text),
      FieldSpec('destination_airport', _text),
      FieldSpec('departure', FieldType.dateTime),
      FieldSpec('arrival', FieldType.dateTime),
    ],
  ),
  'perturbation': FicheSpec([
    FieldSpec('mode', FieldType.choice, choices: ['train', 'vol']),
    FieldSpec('carrier', _text),
    FieldSpec('service_number', _text),
    FieldSpec('origin', _text),
    FieldSpec('destination', _text),
    FieldSpec('scheduled_departure', FieldType.dateTime),
    FieldSpec('delay_minutes', FieldType.minutes),
    FieldSpec('cancelled', FieldType.flag),
  ]),
  'commande': FicheSpec([
    FieldSpec('merchant', _text),
    FieldSpec('order_reference', _text),
    FieldSpec('ordered_on', FieldType.date),
    FieldSpec('total_price', FieldType.amount),
    FieldSpec('promised_delivery_by', FieldType.date),
  ], hasItems: true),
  'livraison': FicheSpec([
    FieldSpec('carrier', _text),
    FieldSpec('tracking_number', _text),
    FieldSpec('order_reference', _text),
    FieldSpec('status', FieldType.choice, choices: ['expedie', 'en_cours', 'livre', 'echec', 'retarde']),
    FieldSpec('event_date', FieldType.date),
    FieldSpec('promised_date', FieldType.date),
  ]),
  'remboursement': FicheSpec([
    FieldSpec('merchant', _text),
    FieldSpec('order_reference', _text),
    FieldSpec('amount', FieldType.amount),
    FieldSpec('refunded_on', FieldType.date),
  ]),
  'retour': FicheSpec([
    FieldSpec('merchant', _text),
    FieldSpec('order_reference', _text),
    FieldSpec('requested_on', FieldType.date),
    FieldSpec('expected_refund', FieldType.amount),
  ]),
};

/// Les valeurs d'une fiche telles que l'écran les manipule.
///
/// - texte, montant, minutes : `String` ("" = vide) ;
/// - date, date et heure : `DateTime?` (heure locale écrite dans l'email) ;
/// - case à cocher : `bool` ; choix : `String?`.
class FicheDraft {
  FicheDraft(this.spec, this.values, this.segments, this.items);

  factory FicheDraft.fromJson(FicheSpec spec, Map<String, dynamic>? json, {String decimalSeparator = ','}) {
    final data = json ?? const <String, dynamic>{};
    final segments = [
      for (final segment in (data['segments'] as List? ?? const []).whereType<Map<String, dynamic>>())
        _valuesFromJson(spec.segments, segment, decimalSeparator),
    ];
    // Une fiche à trajets vide propose quand même un premier trajet à remplir.
    if (spec.segments.isNotEmpty && segments.isEmpty) segments.add(_valuesFromJson(spec.segments, {}, ''));
    final items = (data['items'] as List? ?? const []).whereType<String>().join('\n');
    return FicheDraft(spec, _valuesFromJson(spec.fields, data, decimalSeparator), segments, items);
  }

  final FicheSpec spec;
  final Map<String, Object?> values;
  final List<Map<String, Object?>> segments;
  String items;

  void addSegment() {
    if (segments.length < FicheSpec.maxSegments) segments.add(_valuesFromJson(spec.segments, {}, ''));
  }

  /// La fiche au format du serveur. Les erreurs de saisie (montant illisible)
  /// sont signalées par les champs du formulaire avant d'arriver ici.
  Map<String, dynamic> toJson() {
    final json = _valuesToJson(spec.fields, values);
    if (spec.segments.isNotEmpty) {
      json['segments'] = [
        for (final segment in segments)
          if (_valuesToJson(spec.segments, segment).values.any((v) => v != null)) _valuesToJson(spec.segments, segment),
      ];
    }
    if (spec.hasItems) {
      json['items'] = [
        for (final line in items.split('\n'))
          if (line.trim().isNotEmpty) line.trim(),
      ].take(FicheSpec.maxItems).toList();
    }
    return json;
  }
}

Map<String, Object?> _valuesFromJson(List<FieldSpec> fields, Map<String, dynamic> json, String separator) => {
  for (final field in fields) field.key: _fromJson(field, json[field.key], separator),
};

Object? _fromJson(FieldSpec field, Object? value, String separator) => switch (field.type) {
  FieldType.text => value is String ? value : '',
  FieldType.amount => value is num ? value.toStringAsFixed(2).replaceAll('.', separator) : '',
  FieldType.minutes => value is num ? value.toInt().toString() : '',
  FieldType.date || FieldType.dateTime => value is String ? DateTime.tryParse(value) : null,
  FieldType.flag => value == true,
  FieldType.choice => value is String && field.choices.contains(value) ? value : null,
};

Map<String, dynamic> _valuesToJson(List<FieldSpec> fields, Map<String, Object?> values) => {
  for (final field in fields) field.key: _toJson(field, values[field.key]),
};

Object? _toJson(FieldSpec field, Object? value) {
  switch (field.type) {
    case FieldType.text:
      final text = (value as String? ?? '').trim();
      return text.isEmpty ? null : text;
    case FieldType.amount:
      final amount = parseAmount(value as String? ?? '');
      return amount == null || amount.isNaN ? null : amount;
    case FieldType.minutes:
      return int.tryParse((value as String? ?? '').trim());
    case FieldType.date:
      return value is DateTime ? _isoDate(value) : null;
    case FieldType.dateTime:
      return value is DateTime ? '${_isoDate(value)}T${_two(value.hour)}:${_two(value.minute)}:00' : null;
    case FieldType.flag:
      return value == true;
    case FieldType.choice:
      return value;
  }
}

String _two(int n) => n.toString().padLeft(2, '0');
String _isoDate(DateTime d) => '${d.year.toString().padLeft(4, '0')}-${_two(d.month)}-${_two(d.day)}';

/// "87,40", "87.4", "1 234,50 €" -> 87.4, 1234.5. Vide -> null. Illisible -> NaN.
double? parseAmount(String text) {
  final cleaned = text.replaceAll(RegExp(r'[\s  €]|eur', caseSensitive: false), '');
  if (cleaned.isEmpty) return null;
  if (!RegExp(r'^\d+([.,]\d{1,2})?$').hasMatch(cleaned)) return double.nan;
  return double.parse(cleaned.replaceAll(',', '.'));
}
