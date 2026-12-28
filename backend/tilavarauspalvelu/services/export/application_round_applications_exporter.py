import dataclasses
from typing import TYPE_CHECKING, TypedDict

from django.db.models import Max, OuterRef, Prefetch
from django.db.models.functions import Coalesce
from lookup_property import L

from tilavarauspalvelu.enums import ApplicationStatusChoice
from tilavarauspalvelu.exceptions import ApplicationRoundExporterError
from tilavarauspalvelu.models import ApplicationSection, ReservationUnitOption, SuitableTimeRange
from utils.date_utils import local_date, local_date_string, local_time_string, local_timedelta_string
from utils.db import SubqueryCount

from ._base_exporter import BaseCSVExporter, BaseExportRow

if TYPE_CHECKING:
    from collections.abc import Iterable

    from django_stubs_ext import WithAnnotations

    from tilavarauspalvelu.models.application_section.queryset import ApplicationSectionQuerySet

    class ExportedApplicationSectionAnnotations(TypedDict):
        application_status: str
        section_status: str
        option_count: int

    type ExportedApplicationSection = WithAnnotations[ApplicationSection, ExportedApplicationSectionAnnotations]

__all__ = [
    "ApplicationRoundApplicationsCSVExporter",
]


@dataclasses.dataclass
class ApplicationExportRow(BaseExportRow):
    application_id: str = ""
    application_status: str = ""
    applicant: str = ""
    organisation_id: str = ""
    contact_person_first_name: str = ""
    contact_person_last_name: str = ""
    contact_person_email: str = ""
    contact_person_phone: str = ""
    section_id: str = ""
    section_status: str = ""
    section_name: str = ""
    reservations_begin_date: str = ""
    reservations_end_date: str = ""
    municipality: str = ""
    purpose_name: str = ""
    age_group_str: str = ""
    num_persons: str = ""
    applicant_type: str = ""
    applied_reservations_per_week: str = ""
    reservation_min_duration: str = ""
    reservation_max_duration: str = ""
    sport_name: str = ""
    participant_gender_name: str = ""
    league_level: str = ""
    multiple_reservations_per_day_wish: str = ""
    organisation_active_members: str = ""

    primary_monday: str = ""
    primary_tuesday: str = ""
    primary_wednesday: str = ""
    primary_thursday: str = ""
    primary_friday: str = ""
    primary_saturday: str = ""
    primary_sunday: str = ""
    secondary_monday: str = ""
    secondary_tuesday: str = ""
    secondary_wednesday: str = ""
    secondary_thursday: str = ""
    secondary_friday: str = ""
    secondary_saturday: str = ""
    secondary_sunday: str = ""

    def add_time_range(self, *, priority: str, day_of_the_week: str, time_range: SuitableTimeRange) -> None:
        """Add suitable time range to the correct position in the row."""
        key = f"{priority.lower()}_{day_of_the_week.lower()}"
        current_value: str | None = getattr(self, key, None)
        new_value = f"{local_time_string(time_range.begin_time)}-{local_time_string(time_range.end_time)}"
        if current_value is None:
            msg = f"Key {key} not found in {self.__class__.__name__}"
            raise ApplicationRoundExporterError(msg)
        # If the value is already set, append the new time range to the end of the string.
        # Time ranges should be in chronological order.
        if current_value:
            setattr(self, key, f"{current_value}, {new_value}")
        else:
            setattr(self, key, new_value)


class ApplicationRoundApplicationsCSVExporter(BaseCSVExporter["ExportedApplicationSection"]):
    """Exports a CSV file containing application data for a single application round."""

    def __init__(self, application_round_id: int) -> None:
        self.application_round_id = application_round_id
        self.max_options: int = self.queryset.aggregate(max_options=Coalesce(Max("option_count"), 0))["max_options"]
        self.options_part_template: list[str] = [""] * self.max_options

    @property
    def queryset(self) -> ApplicationSectionQuerySet[ExportedApplicationSection, ExportedApplicationSection]:
        return (
            ApplicationSection.objects
            .annotate(
                # Annotate statuses for performance
                application_status=L("application__status"),
                section_status=L("status"),
                option_count=SubqueryCount(
                    ReservationUnitOption.objects.filter(application_section=OuterRef("pk")).values("id"),
                ),
            )
            .filter(
                application__application_round=self.application_round_id,
                suitable_time_ranges__isnull=False,
            )
            .exclude(
                application_status__in=[
                    ApplicationStatusChoice.DRAFT.value,
                    ApplicationStatusChoice.EXPIRED.value,
                ],
            )
            .select_related(
                "application",
                "application__application_round",
                "purpose",
                "age_group",
                "sport",
                "participant_gender",
            )
            .prefetch_related(
                # All suitable time ranges ordered by begin time
                Prefetch(
                    "suitable_time_ranges",
                    SuitableTimeRange.objects.all().order_by("begin_time"),
                ),
                # All reservation unit options ordered by preferred order
                Prefetch(
                    "reservation_unit_options",
                    ReservationUnitOption.objects.select_related(
                        "reservation_unit",
                        "reservation_unit__unit",
                    ).order_by("preferred_order"),
                ),
            )
            .order_by("application__organisation_name")
        )

    @property
    def default_filename(self) -> str:
        today = local_date().isoformat()
        return f"application_round_applications_{self.application_round_id}_{today}"

    def get_header_rows(self) -> Iterable[ApplicationExportRow]:
        return [
            ApplicationExportRow(
                primary_monday="Ensisijaiset aikatoiveet",
                secondary_monday="Toissijaiset aikatoiveet",
            ),
            ApplicationExportRow(
                primary_monday="KAIKKI TILAT",
                secondary_monday="KAIKKI TILAT",
            ),
            ApplicationExportRow(
                application_id="hakemuksen numero",
                application_status="hakemuksen tila",
                applicant="hakija",
                organisation_id="y-tunnus",
                contact_person_first_name="yhteyshenkilö etunimi",
                contact_person_last_name="yhteyshenkilö sukunimi",
                contact_person_email="sähköpostiosoite",
                contact_person_phone="yhteyshenkilön puh",
                section_id="hakemusosan numero",
                section_status="hakemusosan tila",
                section_name="varauksen nimi",
                reservations_begin_date="hakijan ilmoittaman kauden alkupäivä",
                reservations_end_date="hakijan ilmoittaman kauden loppupäivä",
                municipality="kotikunta",
                purpose_name="vuoronkäyttötarkoitus",
                age_group_str="ikäryhmä",
                num_persons="osallistujamäärä",
                applicant_type="hakijan tyyppi",
                applied_reservations_per_week="vuoroja, kpl / vko",
                reservation_min_duration="minimi aika",
                reservation_max_duration="maksimi aika",
                sport_name="laji",
                participant_gender_name="osallistujien sukupuoli",
                league_level="sarjataso",
                multiple_reservations_per_day_wish="toive useammasta vuorosta päivässä",
                organisation_active_members="aktiiviharrastajien määrä",
                primary_monday="ma",
                primary_tuesday="ti",
                primary_wednesday="ke",
                primary_thursday="to",
                primary_friday="pe",
                primary_saturday="la",
                primary_sunday="su",
                secondary_monday="ma",
                secondary_tuesday="ti",
                secondary_wednesday="ke",
                secondary_thursday="to",
                secondary_friday="pe",
                secondary_saturday="la",
                secondary_sunday="su",
            ).with_extra(
                extra=[f"tilatoive {i}" for i in range(1, self.max_options + 1)],
            ),
        ]

    def get_data_rows(self, instance: ExportedApplicationSection) -> Iterable[ApplicationExportRow]:
        application = instance.application

        row = ApplicationExportRow(
            application_id=str(instance.application.id),
            application_status=instance.application_status,
            section_id=str(instance.id),
            section_status=instance.section_status,
            section_name=instance.name,
            municipality=application.municipality or "",
            num_persons=str(instance.num_persons),
            applicant_type=application.applicant_type or "",
            applicant=application.applicant,
            applied_reservations_per_week=str(instance.applied_reservations_per_week),
            contact_person_first_name=application.contact_person_first_name,
            contact_person_last_name=application.contact_person_last_name,
            contact_person_email=application.contact_person_email or "",
            contact_person_phone=application.contact_person_phone_number,
            reservation_min_duration=local_timedelta_string(instance.reservation_min_duration),
            reservation_max_duration=local_timedelta_string(instance.reservation_max_duration),
            reservations_begin_date=local_date_string(instance.reservations_begin_date),
            reservations_end_date=local_date_string(instance.reservations_end_date),
            organisation_id=application.organisation_identifier,
            sport_name=instance.sport_other,
            league_level=instance.league_level,
            multiple_reservations_per_day_wish=instance.multiple_reservations_per_day_wish,
        )

        if instance.purpose is not None:
            row.purpose_name = instance.purpose.name

        if instance.age_group is not None:
            row.age_group_str = str(instance.age_group)

        if instance.sport is not None:
            row.sport_name = instance.sport.name

        if instance.participant_gender is not None:
            row.participant_gender_name = instance.participant_gender.name

        if application.organisation_active_members is not None:
            row.organisation_active_members = str(application.organisation_active_members)

        for time_range in instance.suitable_time_ranges.all():
            row.add_time_range(
                priority=time_range.priority, day_of_the_week=time_range.day_of_the_week, time_range=time_range
            )

        # Add reservation unit options to the end.
        options_part: list[str] = self.options_part_template.copy()
        for i, option in enumerate(instance.reservation_unit_options.all()):
            options_part[i] = f"{option.reservation_unit.name}, {option.reservation_unit.unit.name}"

        row.extra = options_part
        return [row]
