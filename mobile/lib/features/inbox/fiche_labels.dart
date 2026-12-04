/// Libellés des champs des fiches, dans la langue de l'utilisateur.
library;

import '../../l10n/generated/app_localizations.dart';

String fieldLabel(AppLocalizations l10n, String kind, String key) => switch (key) {
  'booking_reference' => l10n.fieldBookingReference,
  'total_price' => l10n.fieldTotalPrice,
  // « carrier » : la marque pour un train réservé, le transporteur ailleurs.
  'carrier' when kind == 'train' => l10n.fieldTrainBrand,
  'carrier' when kind == 'livraison' => l10n.fieldParcelCarrier,
  'carrier' => l10n.fieldCarrier,
  'train_number' => l10n.fieldTrainNumber,
  'origin' => l10n.fieldOrigin,
  'destination' => l10n.fieldDestination,
  'departure' || 'scheduled_departure' => l10n.fieldDeparture,
  'arrival' => l10n.fieldArrival,
  'airline' => l10n.fieldAirline,
  'flight_number' => l10n.fieldFlightNumber,
  'origin_airport' => l10n.fieldOriginAirport,
  'destination_airport' => l10n.fieldDestinationAirport,
  'mode' => l10n.fieldMode,
  'service_number' => l10n.fieldServiceNumber,
  'delay_minutes' => l10n.fieldDelayMinutes,
  'cancelled' => l10n.fieldCancelled,
  'merchant' => l10n.fieldMerchant,
  'order_reference' => l10n.fieldOrderReference,
  'ordered_on' => l10n.fieldOrderedOn,
  'promised_delivery_by' => l10n.fieldPromisedDeliveryBy,
  'tracking_number' => l10n.fieldTrackingNumber,
  'status' => l10n.fieldDeliveryStatus,
  'event_date' => l10n.fieldEventDate,
  'promised_date' => l10n.fieldPromisedDate,
  'amount' => l10n.fieldRefundAmount,
  'refunded_on' => l10n.fieldRefundedOn,
  'requested_on' => l10n.fieldRequestedOn,
  'expected_refund' => l10n.fieldExpectedRefund,
  _ => key,
};

String choiceLabel(AppLocalizations l10n, String value) => switch (value) {
  'train' => l10n.kindTrain,
  'vol' => l10n.kindFlight,
  'expedie' => l10n.deliveryShipped,
  'en_cours' => l10n.deliveryInTransit,
  'livre' => l10n.deliveryDelivered,
  'echec' => l10n.deliveryFailed,
  'retarde' => l10n.deliveryLate,
  _ => value,
};
