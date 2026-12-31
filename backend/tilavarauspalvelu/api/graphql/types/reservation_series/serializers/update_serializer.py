from typing import TYPE_CHECKING, Any

from django.db import transaction
from graphene_django_extensions import NestingModelSerializer
from rest_framework import serializers

from tilavarauspalvelu.models import Reservation, ReservationSeries
from utils.fields.serializer import input_only_field

if TYPE_CHECKING:
    from tilavarauspalvelu.typing import ReservationDetails

__all__ = [
    "ReservationSeriesUpdateSerializer",
]


class ReservationSeriesReservationUpdateSerializer(NestingModelSerializer[Reservation]):
    class Meta:
        model = Reservation
        fields = [
            "name",
            "description",
            "num_persons",
            "working_memo",
            #
            "applying_for_free_of_charge",
            "free_of_charge_reason",
            #
            "reservee_identifier",
            "reservee_first_name",
            "reservee_last_name",
            "reservee_email",
            "reservee_phone",
            "reservee_organisation_name",
            "reservee_address_zip",
            "reservee_type",
            #
            "purpose",
            "municipality",
            "age_group",
        ]
        extra_kwargs = {field: {"required": False} for field in fields}


class ReservationSeriesUpdateSerializer(NestingModelSerializer[ReservationSeries]):
    """Update reservation series and its reservation data."""

    instance: ReservationSeries

    reservation_details = ReservationSeriesReservationUpdateSerializer(
        required=False,
        write_only=True,
        validators=[input_only_field],
    )
    skip_reservations = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True,
        write_only=True,
        validators=[input_only_field],
    )

    class Meta:
        model = ReservationSeries
        fields = [
            "pk",
            "name",
            "description",
            "age_group",
            "reservation_details",
            "skip_reservations",
        ]
        extra_kwargs = {
            "name": {"required": False},
            "description": {"required": False},
            "age_group": {"required": False},
        }

    def save(self, **kwargs: Any) -> ReservationSeries:
        reservation_details: ReservationDetails = self.initial_data.get("reservation_details", {})
        skip_reservations = self.initial_data.get("skip_reservations", [])

        age_group: int | None = self.validated_data.get("age_group")
        if age_group is not None:
            reservation_details.setdefault("age_group", age_group)

        description: str | None = self.validated_data.get("description")
        if description is not None:
            reservation_details.setdefault("working_memo", description)

        reservations = Reservation.objects.filter(reservation_series=self.instance).exclude(pk__in=skip_reservations)

        # Relations are given as primary keys, so they must be set through the ID attribute.
        attribute_names = {field.name: field.attname for field in Reservation._meta.concrete_fields}

        with transaction.atomic():
            instance = super().save()

            # Save each reservation separately, so that the changes are in the audit log and HTML is cleaned.
            for reservation in reservations:
                for field_name, value in reservation_details.items():
                    setattr(reservation, attribute_names[field_name], value)

                reservation.save(update_fields=list(reservation_details))

        return instance
