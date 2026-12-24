import pytest
from django.contrib.admin import AdminSite
from django.forms import ModelMultipleChoiceField
from django.test import RequestFactory

from tilavarauspalvelu.admin.reservation_unit.admin import ReservationUnitAdmin
from tilavarauspalvelu.models import ReservationUnit

from tests.factories import EquipmentFactory, IntendedUseFactory, ReservationUnitFactory

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_reservation_unit_admin__archived_options__many_to_many_fields_keep_current_values() -> None:
    current_intended_use = IntendedUseFactory.create(is_archived=True)
    other_intended_use = IntendedUseFactory.create()
    IntendedUseFactory.create(is_archived=True)

    current_equipment = EquipmentFactory.create(is_archived=True)
    other_equipment = EquipmentFactory.create()
    EquipmentFactory.create(is_archived=True)

    reservation_unit = ReservationUnitFactory.create(
        intended_uses=[current_intended_use],
        equipments=[current_equipment],
    )

    request = RequestFactory().get(f"/admin/reservation_units/reservationunit/{reservation_unit.id}/change/")
    reservation_unit_admin = ReservationUnitAdmin(ReservationUnit, AdminSite())
    ReservationUnitModelForm = reservation_unit_admin.get_form(request, obj=reservation_unit)
    form = ReservationUnitModelForm(instance=reservation_unit)

    intended_uses_field = form.fields["intended_uses"]
    assert isinstance(intended_uses_field, ModelMultipleChoiceField)
    assert intended_uses_field.queryset is not None
    intended_use_pks = sorted(intended_use.pk for intended_use in intended_uses_field.queryset)
    assert intended_use_pks == sorted([current_intended_use.pk, other_intended_use.pk])

    equipments_field = form.fields["equipments"]
    assert isinstance(equipments_field, ModelMultipleChoiceField)
    assert equipments_field.queryset is not None
    equipment_pks = sorted(equipment.pk for equipment in equipments_field.queryset)
    assert equipment_pks == sorted([current_equipment.pk, other_equipment.pk])
