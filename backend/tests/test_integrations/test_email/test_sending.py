from typing import TYPE_CHECKING

from tilavarauspalvelu.integrations.email.sending import (
    send_emails_in_batches_task,
    send_multiple_emails_in_batches_task,
)
from tilavarauspalvelu.integrations.email.typing import EmailData
from tilavarauspalvelu.typing import EmailAttachment
from utils.date_utils import local_datetime

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import Settings


def test_send_emails_in_batches_task(settings: Settings, outbox: list[EmailMultiAlternatives]) -> None:
    settings.SEND_EMAILS = True
    send_emails_in_batches_task(
        EmailData(
            recipients=["user@example.com"],
            subject="subject",
            text_content="content",
            html_content="<html>content</html>",
            valid_until=local_datetime(),
        )
    )

    assert len(outbox) == 1

    assert outbox[0].subject == "subject"
    assert outbox[0].body == "content"
    assert outbox[0].bcc == ["user@example.com"]
    assert outbox[0].alternatives == [("<html>content</html>", "text/html")]


def test_send_emails_in_batches_task__send_emails_off(settings: Settings, outbox: list[EmailMultiAlternatives]) -> None:
    settings.SEND_EMAILS = False
    send_emails_in_batches_task(
        EmailData(
            recipients=["user@example.com"],
            subject="subject",
            text_content="content",
            html_content="<html>content</html>",
            valid_until=local_datetime(),
        )
    )

    assert len(outbox) == 0


def test_send_emails_in_batches_task__multiple_batches(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    settings.EMAIL_MAX_RECIPIENTS = 2
    send_emails_in_batches_task(
        EmailData(
            recipients=["user1@example.com", "user2@example.com", "user3@example.com"],
            subject="subject",
            text_content="content",
            html_content="<html>content</html>",
            valid_until=local_datetime(),
        )
    )

    assert len(outbox) == 2

    assert outbox[0].subject == "subject"
    assert outbox[0].body == "content"
    assert outbox[0].bcc == ["user1@example.com", "user2@example.com"]
    assert outbox[0].alternatives == [("<html>content</html>", "text/html")]

    assert outbox[1].subject == "subject"
    assert outbox[1].body == "content"
    assert outbox[1].bcc == ["user3@example.com"]
    assert outbox[1].alternatives == [("<html>content</html>", "text/html")]


def test_send_emails_in_batches_task__attachments(settings: Settings, outbox: list[EmailMultiAlternatives]) -> None:
    settings.SEND_EMAILS = True
    send_emails_in_batches_task(
        EmailData(
            recipients=["user@example.com"],
            subject="subject",
            text_content="content",
            html_content="<html>content</html>",
            attachments=[EmailAttachment(filename="file.txt", content="content", mimetype="text/plain")],
            valid_until=local_datetime(),
        )
    )

    assert len(outbox) == 1

    assert outbox[0].attachments == [("file.txt", "content", "text/plain")]


def test_send_multiple_emails_in_batches_task(settings: Settings, outbox: list[EmailMultiAlternatives]) -> None:
    settings.SEND_EMAILS = True
    emails = [
        EmailData(
            recipients=["user1@example.com"],
            subject="subject 1",
            text_content="content 1",
            html_content="<html>content 1</html>",
            attachments=[],
            valid_until=local_datetime(),
        ),
        EmailData(
            recipients=["user2@example.com"],
            subject="subject 2",
            text_content="content 2",
            html_content="<html>content 2</html>",
            attachments=[],
            valid_until=local_datetime(),
        ),
    ]

    send_multiple_emails_in_batches_task(emails=emails)

    assert len(outbox) == 2

    assert outbox[0].subject == "subject 1"
    assert outbox[0].body == "content 1"
    assert outbox[0].bcc == ["user1@example.com"]
    assert outbox[0].alternatives == [("<html>content 1</html>", "text/html")]

    assert outbox[1].subject == "subject 2"
    assert outbox[1].body == "content 2"
    assert outbox[1].bcc == ["user2@example.com"]
    assert outbox[1].alternatives == [("<html>content 2</html>", "text/html")]
