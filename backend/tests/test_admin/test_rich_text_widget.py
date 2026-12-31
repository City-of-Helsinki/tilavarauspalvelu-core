import pytest
from django.contrib.admin import AdminSite
from django.test import RequestFactory
from django_prose_editor.widgets import AdminProseEditorWidget

from tilavarauspalvelu.admin.reservation_unit.admin import ReservationUnitAdmin
from tilavarauspalvelu.models import ReservationUnit

from tests.factories import ReservationUnitFactory

pytestmark = [
    pytest.mark.django_db,
]


# ── ProseEditor admin fields ──


def test_reservation_unit_admin__prose_editor__initializes_translated_descriptions() -> None:
    reservation_unit: ReservationUnit = ReservationUnitFactory.create(
        description_fi="<p>Finnish description</p>",
        description_en="<p>English description</p>",
        description_sv="<p>Swedish description</p>",
    )
    request = RequestFactory().get("/admin/")
    reservation_unit_admin = ReservationUnitAdmin(ReservationUnit, AdminSite())
    form_class = reservation_unit_admin.get_form(request, obj=reservation_unit)
    form = form_class(instance=reservation_unit)
    description_widget = form.fields["description_fi"].widget
    assert "prose_editor_i18n" in str(description_widget.media)

    for language, value in [
        ("fi", "<p>Finnish description</p>"),
        ("en", "<p>English description</p>"),
        ("sv", "<p>Swedish description</p>"),
    ]:
        field = form[f"description_{language}"]

        assert isinstance(form.fields[f"description_{language}"].widget, AdminProseEditorWidget)
        assert field.value() == value
