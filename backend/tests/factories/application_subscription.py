from __future__ import annotations

import uuid

import factory

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus, Language
from tilavarauspalvelu.models import ApplicationSubscription

from ._base import ForeignKeyFactory, ForwardOneToOneFactory, GenericDjangoModelFactory

__all__ = [
    "ApplicationSubscriptionFactory",
]


class ApplicationSubscriptionFactory(GenericDjangoModelFactory[ApplicationSubscription]):
    class Meta:
        model = ApplicationSubscription

    application = ForwardOneToOneFactory("tests.factories.ApplicationFactory", required=True)
    merchant = ForeignKeyFactory("tests.factories.PaymentMerchantFactory", required=True)

    remote_id = factory.LazyFunction(uuid.uuid4)
    subscription_id = None
    checkout_url = ""
    status = ApplicationSubscriptionStatus.DRAFT
    language = Language.FI

    confirmed_at = None
