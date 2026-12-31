import os

from django.core.management import call_command

from tilavarauspalvelu.exceptions import DataCreationError
from tilavarauspalvelu.models import Unit

from .create_caisa import _create_caisa
from .create_misc import _create_banner_notifications, _create_general_terms_of_use, _create_periodic_tasks
from .create_permissions import _create_unit_groups, _set_user_group_permissions, _set_user_roles
from .create_pricing_groups import _create_reservation_price_lines, _create_shared_pricing_group
from .create_reservation_related_things import (
    _create_age_groups,
    _create_cancellation_rules,
    _create_deny_reasons,
    _create_hauki_resources,
    _create_participant_genders,
    _create_payment_merchant,
    _create_reservation_purposes,
    _create_specific_terms_of_use,
    _create_sports,
    _create_tax_levels,
)
from .create_reservation_units import _create_reservation_units
from .create_reservations import (
    _create_payment_orders,
    _create_reservation_series,
    _create_reservations,
    _deny_and_cancel_normal_reservations,
)
from .create_seasonal_booking import (
    _cancel_unconfirmed_applications,
    _create_application_rounds,
    _create_paid_sports_application_round_with_results_sent,
)
from .create_users import _create_users
from .utils import defer_reservation_unit_create_operations, with_logs


@with_logs
@defer_reservation_unit_create_operations
def create_test_data(*, flush: bool = True, number_of_days_that_have_reservations: int = 14) -> None:
    if flush:
        _clear_database()

    _create_users()
    _create_general_terms_of_use()

    hauki_resources = _create_hauki_resources()
    terms_of_use = _create_specific_terms_of_use()
    cancellation_rules = _create_cancellation_rules()
    tax_levels = _create_tax_levels()
    payment_merchant = _create_payment_merchant()

    _create_reservation_units(
        terms_of_use=terms_of_use,
        cancellation_rules=cancellation_rules,
        hauki_resources=hauki_resources,
        tax_levels=tax_levels,
        payment_merchant=payment_merchant,
    )

    reservation_purposes = _create_reservation_purposes()
    age_groups = _create_age_groups()
    deny_reasons = _create_deny_reasons()
    _create_sports()
    _create_participant_genders()

    handled_payment_due_by_by_pk = _create_reservations(
        reservation_purposes=reservation_purposes,
        age_groups=age_groups,
        number_of_days_that_have_reservations=number_of_days_that_have_reservations,
    )

    _create_reservation_series(
        terms_of_use=terms_of_use,
        cancellation_rules=cancellation_rules,
        hauki_resources=hauki_resources,
        tax_level=tax_levels["tax_free"],
        reservation_purposes=reservation_purposes,
        age_groups=age_groups,
    )

    _create_application_rounds(
        reservation_purposes=reservation_purposes,
        age_groups=age_groups,
    )

    _create_banner_notifications()
    _create_periodic_tasks()

    _create_caisa(tax_levels=tax_levels, payment_merchant=payment_merchant)

    # Create these after all units, so that they include every unit.
    # The shared pricing group needs the unit groups.
    _create_unit_groups()

    _set_user_group_permissions()
    _set_user_roles()

    _create_shared_pricing_group(tax_levels=tax_levels)

    # Its reservations get prices from the shared pricing group of the sports rounds, which needs the unit groups.
    # The unit groups need Caisa, which cannot come before the other rounds, or they would take its seasonal units.
    _create_paid_sports_application_round_with_results_sent(
        reservation_purposes=reservation_purposes,
        age_groups=age_groups,
    )

    _create_reservation_price_lines()
    _create_payment_orders(handled_payment_due_by_by_pk=handled_payment_due_by_by_pk)
    _deny_and_cancel_normal_reservations(
        reservation_pks=list(handled_payment_due_by_by_pk),
        deny_reasons=deny_reasons,
    )
    _cancel_unconfirmed_applications()

    # One merchant for every unit, so that one merchant in Verkkokauppa is enough for all paid reservation units.
    Unit.objects.update(payment_merchant=payment_merchant)


@with_logs
def _clear_database() -> None:
    if os.getenv("DJANGO_SETTINGS_ENVIRONMENT") == "Production":
        msg = "Hey! This is the production environment! Don't just go flushing the database! >:("
        raise DataCreationError(msg)

    call_command("flush", "--noinput", allow_cascade=True)
