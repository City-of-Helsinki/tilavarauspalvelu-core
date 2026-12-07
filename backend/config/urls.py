from typing import TYPE_CHECKING

from csp.constants import SELF, UNSAFE_INLINE
from csp.decorators import csp_replace
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path, reverse
from health_check.views import HealthCheckView

from tilavarauspalvelu.admin.app_list import group_admin_app_list
from tilavarauspalvelu.api.gdpr.views import TilavarauspalveluGDPRAPIView
from tilavarauspalvelu.api.graphql.views import SentryGraphQLView
from tilavarauspalvelu.api.rest.views import (
    csrf_view,
    liveness_check,
    readiness_check,
    redirect_to_hauki,
    redirect_to_verkkokauppa_for_application_confirmation,
    redirect_to_verkkokauppa_for_pending_reservations,
    reservable_time_spans_export,
    reservation_ical,
    reservation_statistics_export,
    reservation_unit_export,
    robot_email_cache,
    robot_test_data_create_view,
    terms_of_use_pdf,
)
from tilavarauspalvelu.api.webhooks.urls import webhook_router

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponseBase


# --- Update Admin site context --------------------------------------------------------------------------------------


# Mock the `each_context` method to add some custom context variables.
original_each_context = admin.site.each_context
admin.site.each_context = lambda request: (  # type: ignore[method-assign]
    original_each_context(request)
    | {
        "version": settings.APP_VERSION,
        "environment_name": settings.ENVIRONMENT_NAME,
        # The helauth variables need to be added, since we subclass `helusers.tunnistamo_oidc.TunnistamoOIDCAuth`
        # with `config.auth.ProxyTunnistamoOIDCAuthBackend` for optimizing request user fetching.
        # `helusers.admin_site.AdminSite.each_context` refers to the original backend by
        # string reference, so subclasses won't have the login/logout urls added.
        "helsinki_provider_installed": True,
        "helsinki_login_url": reverse("helusers:auth_login"),
        "helsinki_logout_url": reverse("helusers:auth_logout"),
    }
)

# Group the models on the admin index page and in the sidebar by topic.
# The app pages, such as '/admin/tilavarauspalvelu/', keep the default list.
original_get_app_list = admin.site.get_app_list
admin.site.get_app_list = lambda request, app_label=None: (  # type: ignore[method-assign]
    group_admin_app_list(original_get_app_list(request))
    if app_label is None
    else original_get_app_list(request, app_label)
)


# --- CSP Overrides --------------------------------------------------------------------------------------------------


# Note: These are needed by GraphiQL interface
@csp_replace({
    "script-src": [SELF, UNSAFE_INLINE, "blob:", "https://cdn.jsdelivr.net;"],
    "style-src": [SELF, UNSAFE_INLINE, "https://cdn.jsdelivr.net;"],
    "connect-src": [SELF, "https://cdn.jsdelivr.net;"],
})
def graphql_view_with_csp_decorator(request: HttpRequest) -> HttpResponseBase:
    return SentryGraphQLView.as_view(graphiql=settings.GRAPHIQL_ENABLED)(request)


# --- URL Patterns ---------------------------------------------------------------------------------------------------


urlpatterns = [
    path("graphql/", graphql_view_with_csp_decorator),
    path("admin/", admin.site.urls),
    path("v1/reservation_calendar/<int:pk>/", reservation_ical, name="reservation_calendar"),
    path(
        "v1/pay_pending_reservation/<int:pk>/",
        redirect_to_verkkokauppa_for_pending_reservations,
        name="verkkokauppa_pending_reservation",
    ),
    path(
        "v1/confirm_application/<int:pk>/",
        redirect_to_verkkokauppa_for_application_confirmation,
        name="verkkokauppa_confirm_application",
    ),
    path("v1/create_robot_test_data/", robot_test_data_create_view, name="robot_test_data"),
    path("v1/edit_opening_hours/", redirect_to_hauki, name="edit_opening_hours"),
    path("v1/terms_of_use_pdf/", terms_of_use_pdf, name="terms_of_use_pdf"),
    path("v1/webhook/", include(webhook_router.urls)),
    path("v1/palvelukartta/", include("tilavarauspalvelu.api.palvelukartta.urls")),
    path("pysocial/", include("social_django.urls", namespace="social")),
    path("helauth/", include("tilavarauspalvelu.api.helauth.urls")),
    re_path(
        # GDPR UUID's are v1, not v4!
        r"gdpr/v1/user/(?P<uuid>[\da-fA-F]{8}-[\da-fA-F]{4}-[\da-fA-F]{4}-[\da-fA-F]{4}-[\da-fA-F]{12})/?$",
        TilavarauspalveluGDPRAPIView.as_view(),
        name="gdpr_v1",
    ),
    path("tinymce/", include("tinymce.urls")),
    path("csrf/", csrf_view),
    path(
        "monitoring/system-status/",
        HealthCheckView.as_view(
            checks=[
                "health_check.Cache",
                "health_check.Database",
                "config.health_checks.CeleryHealthCheck",
                "config.health_checks.RedisSentinelHealthCheck",
            ]
        ),
        name="health_check",
    ),
    path("monitoring/liveness/", liveness_check, name="liveness_check"),
    path("monitoring/readiness/", readiness_check, name="readiness_check"),
    path("v1/reports/reservation-units/", reservation_unit_export, name="reservation_unit_export"),
    path("v1/reports/reservation-statistics/", reservation_statistics_export, name="reservation_statistics_export"),
    path("v1/reports/reservable-time-spans/", reservable_time_spans_export, name="reservable_time_spans_export"),
]

if settings.MOCK_VERKKOKAUPPA_API_ENABLED:
    urlpatterns.append(
        path(
            "mock_verkkokauppa/",
            include("tilavarauspalvelu.api.mock_verkkokauppa_api.urls", namespace="mock_verkkokauppa"),
        ),
    )


if settings.ROBOT_EMAIL_ADDRESSES:
    urlpatterns.append(
        path("v1/robot_email_cache/", robot_email_cache, name="robot_email_cache"),
    )

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
