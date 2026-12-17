import datetime
import itertools
import random
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

from django.conf import settings

from tilavarauspalvelu.enums import ReservationUnitImageType, TermsOfUseTypeChoices
from tilavarauspalvelu.models import (
    AgeGroup,
    Equipment,
    EquipmentCategory,
    IntendedUse,
    OriginHaukiResource,
    ParticipantGender,
    PaymentAccounting,
    ReservableTimeSpan,
    ReservationDenyReason,
    ReservationPurpose,
    ReservationUnitCancellationRule,
    Sport,
    TaxLevelRate,
    TermsOfUse,
)
from utils.date_utils import DEFAULT_TIMEZONE, local_start_of_day

from tests.factories import (
    AgeGroupFactory,
    EquipmentCategoryFactory,
    EquipmentFactory,
    IntendedUseFactory,
    OriginHaukiResourceFactory,
    ParticipantGenderFactory,
    PaymentAccountingFactory,
    PaymentMerchantFactory,
    ReservableTimeSpanFactory,
    ReservationDenyReasonFactory,
    ReservationPurposeFactory,
    ReservationUnitCancellationRuleFactory,
    ReservationUnitImageFactory,
    SportFactory,
    TaxLevelFactory,
    TaxLevelRateFactory,
    TermsOfUseFactory,
)

from .utils import IntendedUseData, fetch_image, get_image_path, with_logs

if TYPE_CHECKING:
    from tilavarauspalvelu.models import PaymentMerchant, ReservationUnit, ReservationUnitImage, TaxLevel

    from .utils import TaxLevelKey


# This merchant exists in the Verkkokauppa test environment in the namespace of the dev environment.
# See the 'refresh_test_verkkokauppa_products' management command.
TEST_PAYMENT_MERCHANT_ID = "6ae76a5a-664a-43f4-8a26-ebdc3ebae162"
TEST_PAYMENT_MERCHANT_NAME = "Varaamo dev test merchant"


@with_logs
def _create_equipments() -> list[Equipment]:
    equipment_categories = [EquipmentCategoryFactory.build() for _ in range(10)]
    equipment_categories = EquipmentCategory.objects.bulk_create(equipment_categories)
    equipments = [EquipmentFactory.build(category=random.choice(equipment_categories)) for _ in range(30)]
    equipments.append(EquipmentFactory.build(category=equipment_categories[0], is_archived=True))
    return Equipment.objects.bulk_create(equipments)


@with_logs
def _create_intended_uses() -> list[IntendedUse]:
    intended_use_data: list[IntendedUseData] = [
        IntendedUseData(
            name_fi="Pidä kokous",
            name_en="Hold a meeting",
            name_sv="Håll möte",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Pida_kokous_Maija_Astikainen.jpg"
            ),
            image_filename="Varaamo_Pida_kokous_Maija_Astikainen",
        ),
        IntendedUseData(
            name_fi="Löydä juhlatila",
            name_en="Find a party venue",
            name_sv="Hitta festlokal",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Loyda_juhlatila_Maija_Astikainen.jpg"
            ),
            image_filename="Varaamo_Loyda_juhlatila_Maija_Astikainen",
        ),
        IntendedUseData(
            name_fi="Järjestä tapahtuma",
            name_en="Organise an event",
            name_sv="Arrangera evenemang",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Jarjesta_tapahtuma_Vesa_Laitinen.jpg"
            ),
            image_filename="Varaamo_Jarjesta_tapahtuma_Vesa_Laitinen",
        ),
        IntendedUseData(
            name_fi="Harrasta yhdessä",
            name_en="Engage in hobbies together",
            name_sv="Utöva hobbyer tillsammans",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Harrasta_yhdessa_Maija_Astikainen.jpg"
            ),
            image_filename="Varaamo_Harrasta_yhdessa_Maija_Astikainen",
        ),
        IntendedUseData(
            name_fi="Liiku ja rentoudu",
            name_en="Exercise and relax",
            name_sv="Motionera och koppla av",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Liiku_Maija_Astikainen.jpg"
            ),
            image_filename="Varaamo_Liiku_Maija_Astikainen",
        ),
        IntendedUseData(
            name_fi="Pelaa digitaalisesti",
            name_en="Play digitally",
            name_sv="Spela digitalt",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Pelaa_digitaalisesti_Maija_Astikainen_FmzBTxt.jpg"
            ),
            image_filename="Varaamo_Pelaa_digitaalisesti_Maija_Astikainen_FmzBTxt",
        ),
        IntendedUseData(
            name_fi="Työskentele yksin tai ryhmässä",
            name_en="Work alone or in a group",
            name_sv="Arbeta enskilt eller i grupp",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Tyoskentele_yksin_tai_ryhmassa_Maija_Astikainen.jpg"
            ),
            image_filename="Varaamo_Tyoskentele_yksin_tai_ryhmassa_Maija_Astikainen",
        ),
        IntendedUseData(
            name_fi="Tee musiikkia tai äänitä",
            name_en="Make music or record",
            name_sv="Gör musik eller spela in",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Tee_musiikkia_ja_aanita_Maija_Astikainen.jpg"
            ),
            image_filename="Varaamo_Tee_musiikkia_ja_aanita_Maija_Astikainen",
        ),
        IntendedUseData(
            name_fi="Käytä laitteita",
            name_en="Use equipment",
            name_sv="Använd utrustning",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/Varaamo_Kayta_laitteita2_Maija_Astikainen.jpg"
            ),
            image_filename="Varaamo_Kayta_laitteita2_Maija_Astikainen",
        ),
        IntendedUseData(
            name_fi="Sauno tai mökkeile",
            name_en="Take a sauna or stay in a cabin",
            name_sv="Bada bastu eller bo i stuga",
            image_url=(
                "https://varaamo.test.hel.ninja/media/reservation_unit_purpose_images/Varaamo_sauna_maarit_hohteri.png"
            ),
            image_filename="Varaamo_sauna_maarit_hohteri",
            extension=".png",
        ),
        IntendedUseData(
            name_fi="Järjestä näyttely",
            name_en="Organize an exhibition",
            name_sv="Organisera en utställning",
            image_url=(
                "https://varaamo.test.hel.ninja/"
                "media/reservation_unit_purpose_images/JPG-1_varaamo_jakomaki_2811202_maija_astikainen-3202-Edit.jpg"
            ),
            image_filename="JPG-1_varaamo_jakomaki_2811202_maija_astikainen-3202-Edit",
        ),
    ]

    intended_uses: list[IntendedUse] = []

    add_images = settings.MEDIA_ROOT and settings.DOWNLOAD_IMAGES_FOR_TEST_DATA

    for data in intended_use_data:
        image: str | None = None
        if add_images:
            path = Path(settings.MEDIA_ROOT) / settings.RESERVATION_UNIT_PURPOSE_IMAGES_ROOT / data.image_filename
            path = path.with_suffix(data.extension)
            image_saved = path.exists()
            if not image_saved:
                image_saved = fetch_image(data.image_url, path)

            if image_saved:
                image = f"{settings.RESERVATION_UNIT_PURPOSE_IMAGES_ROOT}/{data.image_filename}{data.extension}"

        intended_use = IntendedUseFactory.build(
            name=data.name_fi,
            name_fi=data.name_fi,
            name_en=data.name_en,
            name_sv=data.name_sv,
            image=image,
        )
        intended_uses.append(intended_use)

    archived_intended_use = IntendedUseFactory.build(
        name="Arkistoitu käyttötarkoitus",
        name_fi="Arkistoitu käyttötarkoitus",
        name_en="Archived intended use",
        name_sv="Arkiverat användningsområde",
        is_archived=True,
    )
    intended_uses.append(archived_intended_use)

    return IntendedUse.objects.bulk_create(intended_uses)


@with_logs
def _create_tax_levels() -> dict[TaxLevelKey, TaxLevel]:
    general = TaxLevelFactory.create(name="Yleinen", name_en="General", name_sv="Allmän", rates=[])
    reduced = TaxLevelFactory.create(name="Alennettu", name_en="Reduced", name_sv="Reducerad", rates=[])
    tax_free = TaxLevelFactory.create(name="Veroton", name_en="Tax free", name_sv="Skattefri", rates=[])
    archived = TaxLevelFactory.create(
        name="Arkistoitu",
        name_en="Archived",
        name_sv="Arkiverad",
        rates=[],
        is_archived=True,
    )

    TaxLevelRate.objects.bulk_create([
        TaxLevelRateFactory.build(tax_level=general, begins=datetime.date(2000, 1, 1), percentage=Decimal(24)),
        TaxLevelRateFactory.build(
            tax_level=general,
            begins=datetime.date(2024, 9, 1),
            percentage=Decimal("25.5"),
            vat_code="48",
        ),
        TaxLevelRateFactory.build(tax_level=reduced, begins=datetime.date(2000, 1, 1), percentage=Decimal(10)),
        TaxLevelRateFactory.build(tax_level=reduced, begins=datetime.date(2025, 1, 1), percentage=Decimal(14)),
        TaxLevelRateFactory.build(
            tax_level=reduced,
            begins=datetime.date(2026, 1, 1),
            percentage=Decimal("13.5"),
            vat_code="47",
        ),
        TaxLevelRateFactory.build(
            tax_level=tax_free,
            begins=datetime.date(2000, 1, 1),
            percentage=Decimal(0),
            vat_code="4U",
        ),
        TaxLevelRateFactory.build(tax_level=archived, begins=datetime.date(2000, 1, 1), percentage=Decimal(10)),
    ])

    return {"general": general, "reduced": reduced, "tax_free": tax_free}


@with_logs
def _create_hauki_resources() -> list[OriginHaukiResource]:
    start_of_day = local_start_of_day()
    today = start_of_day.date()

    resource_id_generator = itertools.count(start=1)

    # Open 24 hours a day
    ReservableTimeSpanFactory.create(
        resource__id=next(resource_id_generator),
        start_datetime=start_of_day,
        end_datetime=start_of_day + datetime.timedelta(days=721),
    )

    time_options: list[list[dict[str, datetime.time]]] = [
        # One reservable segment
        [
            {
                "start_time": datetime.time(10),
                "end_time": datetime.time(20),
            },
        ],
        # Two reservable segments
        [
            {
                "start_time": datetime.time(8),
                "end_time": datetime.time(11),
            },
            {
                "start_time": datetime.time(14),
                "end_time": datetime.time(22),
            },
        ],
    ]

    hauki_resources: list[OriginHaukiResource] = []
    timespans: list[ReservableTimeSpan] = []

    for option in time_options:
        hauki_resource = OriginHaukiResourceFactory.build(id=next(resource_id_generator))
        hauki_resources.append(hauki_resource)

        for time_span in option:
            additional_day = 1 if time_span["start_time"] > time_span["end_time"] else 0

            timespans += [
                ReservableTimeSpanFactory.build(
                    resource=hauki_resource,
                    start_datetime=datetime.datetime.combine(
                        date=today + datetime.timedelta(days=day),
                        time=time_span["start_time"],
                        tzinfo=DEFAULT_TIMEZONE,
                    ),
                    end_datetime=datetime.datetime.combine(
                        date=today + datetime.timedelta(days=day + additional_day),
                        time=time_span["end_time"],
                        tzinfo=DEFAULT_TIMEZONE,
                    ),
                )
                for day in range(721)
            ]

    hauki_resources = OriginHaukiResource.objects.bulk_create(hauki_resources)
    ReservableTimeSpan.objects.bulk_create(timespans)
    return hauki_resources


@with_logs
def _create_specific_terms_of_use() -> dict[TermsOfUseTypeChoices, TermsOfUse]:
    terms_of_use: list[TermsOfUse] = []

    for term_type in TermsOfUseTypeChoices.specific_terms():
        name = term_type.value.replace("_", " ").title()
        terms = TermsOfUseFactory.build(
            id=f"{term_type}_1",
            name=name,
            name_fi=name,
            name_sv=name,
            name_en=name,
            terms_type=term_type,
        )
        terms_of_use.append(terms)

    archived_terms = TermsOfUseFactory.build(
        id="service_archived",
        name="Arkistoidut ehdot",
        name_fi="Arkistoidut ehdot",
        name_sv="Arkiverade villkor",
        name_en="Archived terms",
        terms_type=TermsOfUseTypeChoices.SERVICE,
        is_archived=True,
    )
    TermsOfUse.objects.bulk_create([archived_terms])

    return {term.terms_type: term for term in TermsOfUse.objects.bulk_create(terms_of_use)}


@with_logs
def _create_cancellation_rules() -> list[ReservationUnitCancellationRule]:
    non_handling_rules = [
        ReservationUnitCancellationRuleFactory.build(
            can_be_cancelled_time_before=datetime.timedelta(days=i),
        )
        for i in range(2)
    ]
    non_handling_rules.append(
        ReservationUnitCancellationRuleFactory.build(
            can_be_cancelled_time_before=datetime.timedelta(days=7),
            is_archived=True,
        )
    )
    return ReservationUnitCancellationRule.objects.bulk_create(non_handling_rules)


@with_logs
def _create_reservation_purposes() -> list[ReservationPurpose]:
    reservation_purposes = [
        ReservationPurposeFactory.build()  #
        for _ in range(10)
    ]
    reservation_purposes.append(ReservationPurposeFactory.build(is_archived=True))
    return ReservationPurpose.objects.bulk_create(reservation_purposes)


@with_logs
def _create_deny_reasons() -> list[ReservationDenyReason]:
    deny_reasons = [
        ReservationDenyReasonFactory.build()  #
        for _ in range(10)
    ]
    deny_reasons.append(ReservationDenyReasonFactory.build(is_archived=True))
    return ReservationDenyReason.objects.bulk_create(deny_reasons)


@with_logs
def _create_age_groups() -> list[AgeGroup]:
    combinations = [
        (1, 8),
        (9, 12),
        (13, 17),
        (18, 24),
        (25, 28),
        (29, 64),
        (65, None),
    ]

    age_groups = [
        AgeGroupFactory.build(
            minimum=minimum,
            maximum=maximum,
        )
        for minimum, maximum in combinations
    ]
    age_groups.append(AgeGroupFactory.build(minimum=13, maximum=19, is_archived=True))

    return AgeGroup.objects.bulk_create(age_groups)


@with_logs
def _create_sports() -> list[Sport]:
    names = [
        ("Jalkapallo", "Football", "Fotboll"),
        ("Salibandy", "Floorball", "Innebandy"),
        ("Koripallo", "Basketball", "Basket"),
        ("Lentopallo", "Volleyball", "Volleyboll"),
        ("Jääkiekko", "Ice hockey", "Ishockey"),
        ("Futsal", "Futsal", "Futsal"),
        ("Käsipallo", "Handball", "Handboll"),
        ("Sulkapallo", "Badminton", "Badminton"),
        ("Voimistelu", "Gymnastics", "Gymnastik"),
        ("Tanssi", "Dance", "Dans"),
    ]

    sports = [
        SportFactory.build(
            rank=rank,
            name=name_fi,
            name_fi=name_fi,
            name_en=name_en,
            name_sv=name_sv,
        )
        for rank, (name_fi, name_en, name_sv) in enumerate(names)
    ]
    archived_sport = SportFactory.build(
        rank=len(names),
        name="Pesäpallo",
        name_fi="Pesäpallo",
        name_en="Finnish baseball",
        name_sv="Boboll",
        is_archived=True,
    )
    sports.append(archived_sport)

    return Sport.objects.bulk_create(sports)


@with_logs
def _create_participant_genders() -> list[ParticipantGender]:
    names = [
        # The option for all genders is first (rank 0), so that the frontend can use it as the default.
        ("Kaikille sukupuolille", "For all genders", "För alla kön"),
        ("Naisille tai tytöille", "For women or girls", "För kvinnor eller flickor"),
        ("Miehille tai pojille", "For men or boys", "För män eller pojkar"),
    ]

    participant_genders = [
        ParticipantGenderFactory.build(
            rank=rank,
            name=name_fi,
            name_fi=name_fi,
            name_en=name_en,
            name_sv=name_sv,
        )
        for rank, (name_fi, name_en, name_sv) in enumerate(names)
    ]
    archived_participant_gender = ParticipantGenderFactory.build(
        rank=len(names),
        name="Sekajoukkueille",
        name_fi="Sekajoukkueille",
        name_en="For mixed teams",
        name_sv="För blandade lag",
        is_archived=True,
    )
    participant_genders.append(archived_participant_gender)

    return ParticipantGender.objects.bulk_create(participant_genders)


@with_logs
def _create_payment_merchant() -> PaymentMerchant:
    return PaymentMerchantFactory.create(
        id=TEST_PAYMENT_MERCHANT_ID,
        name=TEST_PAYMENT_MERCHANT_NAME,
    )


@with_logs
def _create_payment_accountings() -> list[PaymentAccounting]:
    accountings = [
        PaymentAccountingFactory.build()  #
        for _ in range(10)
    ]
    return PaymentAccounting.objects.bulk_create(accountings)


def _fetch_and_build_reservation_unit_image(
    reservation_unit: ReservationUnit,
    image_url: str,
    filename: str,
    extension: str = ".jpg",
    image_type: ReservationUnitImageType = ReservationUnitImageType.MAIN,
) -> ReservationUnitImage | None:
    path = get_image_path(image_url, filename, extension)
    if not path:
        return None

    return ReservationUnitImageFactory.build(
        image=path,
        image_type=image_type,
        reservation_unit=reservation_unit,
    )
