import datetime
from decimal import Decimal

from tilavarauspalvelu.enums import ApplicationFormType, TermsOfUseTypeChoices
from tilavarauspalvelu.models import (
    AgeGroup,
    ApplicationRound,
    EquipmentCategory,
    PriceComponent,
    Reservation,
    ReservationUnit,
    Unit,
    User,
)

from tests.factories import (
    AgeGroupFactory,
    ApplicationSectionFactory,
    EquipmentFactory,
    IntendedUseFactory,
    ParticipantGenderFactory,
    ReservationDenyReasonFactory,
    ReservationPurposeFactory,
    ReservationUnitCancellationRuleFactory,
    ReservationUnitTypeFactory,
    SalesItemFactory,
    SportFactory,
    TaxLevelFactory,
    TaxLevelRateFactory,
    TermsOfUseFactory,
    UnitGroupFactory,
)
from tests.factories.application import ApplicationBuilder

from .utils import with_logs


@with_logs
def _create_archived_options() -> None:
    """
    Make one archived row of each dropdown option model, and link it to an existing row where the model has links.
    The dropdowns hide these rows, but the forms of the linked rows still show them as the current value.
    """
    _create_archived_reservation_options()
    _create_archived_reservation_unit_options()
    _create_archived_application_section_options()
    _create_archived_pricing_options()

    ReservationDenyReasonFactory.create(reason="Arkistoitu hylkäyssyy", is_archived=True)

    archived_unit_group = UnitGroupFactory.create(name="Arkistoitu yksikköryhmä", is_archived=True)
    unit = Unit.objects.order_by("pk").first()
    if unit is not None:
        archived_unit_group.units.add(unit)


# Internals


def _create_archived_reservation_options() -> None:
    purpose = ReservationPurposeFactory.create(name="Arkistoitu käyttötarkoitus", is_archived=True)
    age_group = AgeGroupFactory.create(minimum=13, maximum=19, is_archived=True)

    reservation = Reservation.objects.filter(purpose__isnull=False, age_group__isnull=False).order_by("pk").first()
    if reservation is None:
        return

    reservation.purpose = purpose
    reservation.age_group = age_group
    reservation.save(update_fields=["purpose", "age_group"])


def _create_archived_reservation_unit_options() -> None:
    reservation_unit_type = ReservationUnitTypeFactory.create(name="Arkistoitu tyyppi", is_archived=True)
    cancellation_rule = ReservationUnitCancellationRuleFactory.create(
        name="Arkistoitu peruutusehto",
        can_be_cancelled_time_before=datetime.timedelta(days=7),
        is_archived=True,
    )
    service_specific_terms = TermsOfUseFactory.create(
        id="service_archived",
        name="Arkistoidut ehdot",
        terms_type=TermsOfUseTypeChoices.SERVICE,
        is_archived=True,
    )
    intended_use = IntendedUseFactory.create(name="Arkistoitu käyttö", is_archived=True)
    equipment = EquipmentFactory.create(
        name="Arkistoitu varuste",
        category=EquipmentCategory.objects.order_by("pk").first(),
        is_archived=True,
    )

    reservation_unit = ReservationUnit.objects.filter(is_archived=False).order_by("pk").first()
    if reservation_unit is None:
        return

    reservation_unit.reservation_unit_type = reservation_unit_type
    reservation_unit.cancellation_rule = cancellation_rule
    reservation_unit.service_specific_terms = service_specific_terms
    reservation_unit.save(update_fields=["reservation_unit_type", "cancellation_rule", "service_specific_terms"])
    reservation_unit.intended_uses.add(intended_use)
    reservation_unit.equipments.add(equipment)


def _create_archived_application_section_options() -> None:
    sport = SportFactory.create(name="Pesäpallo", is_archived=True)
    participant_gender = ParticipantGenderFactory.create(name="Sekajoukkueille", is_archived=True)

    sports_round = ApplicationRound.objects.filter(application_form=ApplicationFormType.SPORTS_FORM).first()
    if sports_round is None:
        return

    # The sports round has no other applications, so make a draft one for the customer test user.
    application = (
        ApplicationBuilder()
        .in_application_round(sports_round)
        .for_individual()
        .create(
            user=User.objects.get(username="customer"),
            sent_at=None,
            cancelled_at=None,
        )
    )
    ApplicationSectionFactory.create(
        application=application,
        name="Pesäpallovuorot",
        purpose=sports_round.purposes.order_by("pk").first(),
        age_group=AgeGroup.objects.filter(is_archived=False).order_by("pk").first(),
        sport=sport,
        participant_gender=participant_gender,
        reservation_unit_options__reservation_unit=sports_round.reservation_units.order_by("pk").first(),
        reservation_unit_options__preferred_order=1,
    )


def _create_archived_pricing_options() -> None:
    tax_level = TaxLevelFactory.create(name="Arkistoitu", rates=[], is_archived=True)
    TaxLevelRateFactory.create(tax_level=tax_level, begins=datetime.date(2000, 1, 1), percentage=Decimal(10))
    # A price component needs a sales item with the same tax level.
    sales_item = SalesItemFactory.create(
        name="Arkistoitu myyntinimike",
        material="",
        tax_level=tax_level,
        is_archived=True,
    )

    components = PriceComponent.objects.filter(pricing_group__unit_group__isnull=True, amount__gt=0)
    component = components.order_by("pk").first()
    if component is None:
        return

    component.tax_level = tax_level
    component.sales_item = sales_item
    component.save(update_fields=["tax_level", "sales_item"])
