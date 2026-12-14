# type: EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID

from decimal import Decimal
from inspect import cleandoc
from smtplib import SMTPException
from typing import TYPE_CHECKING

import pytest
from django.core.mail import EmailMultiAlternatives
from freezegun import freeze_time

from tilavarauspalvelu.admin.email_template.utils import get_mock_data
from tilavarauspalvelu.enums import ReservationStateChoice
from tilavarauspalvelu.exceptions import MissingValueError
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import (
    get_context_for_seasonal_booking_application_round_handled_paid,
)
from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import Application, EmailMessage
from utils.date_utils import local_datetime

from tests.factories import ApplicationSectionFactory, ReservationFactory, ReservationSeriesFactory
from tests.factories.application import ApplicationBuilder
from tests.helpers import TranslationsFromPOFiles, as_mock, exact, patch_method
from tests.test_integrations.test_email.helpers import (
    BASE_TEMPLATE_CONTEXT_EN,
    BASE_TEMPLATE_CONTEXT_FI,
    BASE_TEMPLATE_CONTEXT_SV,
    EMAIL_CLOSING_HTML_EN,
    EMAIL_CLOSING_TEXT_EN,
    EMAIL_LOGO_HTML,
    html_email_to_text,
)

if TYPE_CHECKING:
    import datetime

    from pytest_django import Settings

    from tilavarauspalvelu.typing import Lang


# ── Helpers ──


NOW = local_datetime(2024, 1, 1, 12)
CONFIRMATION_DEADLINE = local_datetime(2024, 1, 15, 12)


def create_application_with_reservation(
    *,
    amount: Decimal,
    section_count: int = 1,
    confirmation_deadline: datetime.datetime | None = CONFIRMATION_DEADLINE,
    **kwargs: object,
) -> Application:
    application = (
        ApplicationBuilder()
        .results_sent(sections=False)
        .create(
            results_ready_notification_sent_at=None,
            application_round__confirmation_deadline=confirmation_deadline,
            **kwargs,
        )
    )

    for _ in range(section_count):
        section = ApplicationSectionFactory.create(application=application)
        series = ReservationSeriesFactory.create(
            allocated_time_slot__reservation_unit_option__application_section=section,
        )
        ReservationFactory.create(
            reservation_series=series,
            state=ReservationStateChoice.CONFIRMED,
            begins_at=local_datetime(2024, 2, 1, 10),
            ends_at=local_datetime(2024, 2, 1, 11),
            price_lines__amount=amount,
        )

    return application


def paid_email_text_en(*, application_pk: int) -> str:
    body = (
        "Your application has been processed. "
        "Your application has paid reservations. "
        "Confirm your application by 15.1.2024 12:00. "
        "If you do not confirm it by the deadline, its reservations will be cancelled."
    )
    link = f"https://fake.varaamo.hel.fi/en/applications/{application_pk}/view"

    return cleandoc(
        f"""
        Hi

        {body}

        You can view and confirm your application at: {link}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


# ── Context ──


LANGUAGE_CONTEXT = {
    "en": {
        "email_recipient_name": None,
        "title": "Your application has been processed",
        "text_application_handled": "Your application has been processed",
        "text_confirm_application": (
            "Your application has paid reservations. "
            "Confirm your application by 15.1.2024 12:00. "
            "If you do not confirm it by the deadline, its reservations will be cancelled."
        ),
        "confirm_application_url_text": "You can view and confirm your application at",
        "confirm_application_url": "https://fake.varaamo.hel.fi/en/applications/1234/view",
        "confirm_application_url_html": (
            '<a href="https://fake.varaamo.hel.fi/en/applications/1234/view">varaamo.hel.fi</a>'
        ),
        **BASE_TEMPLATE_CONTEXT_EN,
    },
    "fi": {
        "email_recipient_name": None,
        "title": "Hakemuksesi on käsitelty",
        "text_application_handled": "Hakemuksesi on käsitelty",
        "text_confirm_application": (
            "Hakemuksessasi on maksullisia varauksia. "
            "Vahvista hakemuksesi viimeistään 15.1.2024 12:00. "
            "Jos et vahvista hakemusta määräaikaan mennessä, sen varaukset perutaan."
        ),
        "confirm_application_url_text": "Voit tarkastella ja vahvistaa hakemuksesi osoitteessa",
        "confirm_application_url": "https://fake.varaamo.hel.fi/applications/1234/view",
        "confirm_application_url_html": (
            '<a href="https://fake.varaamo.hel.fi/applications/1234/view">varaamo.hel.fi</a>'
        ),
        **BASE_TEMPLATE_CONTEXT_FI,
    },
    "sv": {
        "email_recipient_name": None,
        "title": "Din ansökan har behandlats",
        "text_application_handled": "Din ansökan har behandlats",
        "text_confirm_application": (
            "Din ansökan har avgiftsbelagda bokningar. "
            "Bekräfta din ansökan senast 15.1.2024 12:00. "
            "Om du inte bekräftar den inom utsatt tid avbokas dess bokningar."
        ),
        "confirm_application_url_text": "Du kan se och bekräfta din ansökan på",
        "confirm_application_url": "https://fake.varaamo.hel.fi/sv/applications/1234/view",
        "confirm_application_url_html": (
            '<a href="https://fake.varaamo.hel.fi/sv/applications/1234/view">varaamo.hel.fi</a>'
        ),
        **BASE_TEMPLATE_CONTEXT_SV,
    },
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_context_for_seasonal_booking_application_round_handled_paid(
            language=lang,
            application_id=1234,
            confirmation_deadline=CONFIRMATION_DEADLINE,
        )

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, language=lang)

    assert context == expected


@pytest.mark.django_db
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__get_context__instance() -> None:
    application = create_application_with_reservation(amount=Decimal(10))

    context = get_context_for_seasonal_booking_application_round_handled_paid(application, language="en")

    link = f"https://fake.varaamo.hel.fi/en/applications/{application.pk}/view"
    assert context == {
        **LANGUAGE_CONTEXT["en"],
        "confirm_application_url": link,
        "confirm_application_url_html": f'<a href="{link}">varaamo.hel.fi</a>',
    }


@pytest.mark.django_db
def test_seasonal_booking_application_round_handled_paid__get_context__instance__no_confirmation_deadline() -> None:
    application = create_application_with_reservation(amount=Decimal(10), confirmation_deadline=None)

    msg = "The application round of a paid application has a confirmation deadline."
    with pytest.raises(MissingValueError, match=exact(msg)):
        get_context_for_seasonal_booking_application_round_handled_paid(application, language="en")


# ── Render text ──


@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__render__text() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, language="en")
    text_content = render_text(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, context=context)

    body = (
        "Your application has been processed. "
        "Your application has paid reservations. "
        "Confirm your application by 15.1.2024 12:00. "
        "If you do not confirm it by the deadline, its reservations will be cancelled."
    )
    link = "https://fake.varaamo.hel.fi/en/applications/1234/view"

    assert text_content == cleandoc(
        f"""
        Hi

        {body}

        You can view and confirm your application at: {link}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


# ── Render HTML ──


@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__render__html() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, language="en")
    html_content = render_html(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, context=context)
    text_content = html_email_to_text(html_content)

    link = "https://fake.varaamo.hel.fi/en/applications/1234/view"

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi,**

        Your application has been processed.

        Your application has paid reservations. Confirm your application by 15.1.2024 12:00. If you do not confirm it by the deadline, its reservations will be cancelled.
        You can view and confirm your application at: [varaamo.hel.fi]({link})

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_HTML_EN}
        """  # noqa: E501
    )


# ── Send emails ──


@pytest.mark.django_db
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__send_email(
    outbox: list[EmailMultiAlternatives],
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(amount=Decimal(10), user__preferred_language="en")

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 1

    assert outbox[0].subject == "Your application has been processed"
    assert application.contact_person_email is not None
    assert sorted(outbox[0].bcc) == sorted([application.user.email, application.contact_person_email])
    assert outbox[0].body == paid_email_text_en(application_pk=application.pk)

    application.refresh_from_db()
    assert application.results_ready_notification_sent_at == NOW


@pytest.mark.django_db
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__send_email__applicant_language(
    outbox: list[EmailMultiAlternatives],
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(amount=Decimal(10), user__preferred_language="fi")

    with TranslationsFromPOFiles():
        EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 1

    body = (
        "Hakemuksesi on käsitelty. "
        "Hakemuksessasi on maksullisia varauksia. "
        "Vahvista hakemuksesi viimeistään 15.1.2024 12:00. "
        "Jos et vahvista hakemusta määräaikaan mennessä, sen varaukset perutaan."
    )
    link = f"https://fake.varaamo.hel.fi/applications/{application.pk}/view"

    assert outbox[0].subject == "Hakemuksesi on käsitelty"
    assert outbox[0].body == cleandoc(
        f"""
        Hei

        {body}

        Voit tarkastella ja vahvistaa hakemuksesi osoitteessa: {link}

        Kiitos, kun käytit Varaamoa!
        Ystävällisin terveisin
        Varaamo

        Tämä on automaattinen viesti, johon ei voi vastata. Ota yhteyttä: https://fake.varaamo.hel.fi/feedback?lang=fi.

        Varaa kaupungin tiloja ja laitteita käyttöösi helposti osoitteessa https://fake.varaamo.hel.fi.
        """
    )


@pytest.mark.django_db
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__send_email__free_and_paid(
    outbox: list[EmailMultiAlternatives],
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    free_application = create_application_with_reservation(amount=Decimal(0), user__preferred_language="en")
    paid_application = create_application_with_reservation(amount=Decimal(10), user__preferred_language="en")

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 2

    assert outbox[0].subject == "Your application has been processed"
    assert free_application.contact_person_email is not None
    assert sorted(outbox[0].bcc) == sorted([free_application.user.email, free_application.contact_person_email])
    assert outbox[0].body == cleandoc(
        f"""
        Hi

        Your application has been processed. You can view the result of the processing on the 'My applications' page: https://fake.varaamo.hel.fi/en/applications.

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )

    assert outbox[1].subject == "Your application has been processed"
    assert paid_application.contact_person_email is not None
    assert sorted(outbox[1].bcc) == sorted([paid_application.user.email, paid_application.contact_person_email])
    assert outbox[1].body == paid_email_text_en(application_pk=paid_application.pk)

    sent_at = Application.objects.values_list("results_ready_notification_sent_at", flat=True)
    assert list(sent_at) == [NOW, NOW]


@pytest.mark.django_db
@freeze_time(NOW)
@patch_method(EmailMultiAlternatives.send, side_effect=SMTPException())
def test_seasonal_booking_application_round_handled_paid__send_email__valid_until_confirmation_deadline(
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    create_application_with_reservation(amount=Decimal(10))

    EmailService.send_seasonal_booking_application_round_handled_emails()

    email_message = EmailMessage.objects.get()
    assert email_message.valid_until == CONFIRMATION_DEADLINE


@pytest.mark.django_db
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__send_email__many_sections(
    outbox: list[EmailMultiAlternatives],
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    create_application_with_reservation(amount=Decimal(10), section_count=2)

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 1


@pytest.mark.django_db
@freeze_time(NOW)
@patch_method(SentryLogger.log_message)
def test_seasonal_booking_application_round_handled_paid__send_email__no_recipients(
    outbox: list[EmailMultiAlternatives],
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(
        amount=Decimal(10),
        user__email="",
        contact_person_email="",
    )

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == (
        "No recipients for the 'seasonal booking application round handled paid' email"
    )

    application.refresh_from_db()
    assert application.results_ready_notification_sent_at == NOW


@pytest.mark.django_db
@freeze_time(NOW)
@patch_method(SentryLogger.log_message)
def test_seasonal_booking_application_round_handled_paid__send_email__no_confirmation_deadline(
    outbox: list[EmailMultiAlternatives],
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(amount=Decimal(10), confirmation_deadline=None)

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == (
        "No confirmation deadline for the 'seasonal booking application round handled paid' email"
    )

    application.refresh_from_db()
    assert application.results_ready_notification_sent_at is None
