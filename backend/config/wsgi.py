from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING, Any
from wsgiref.util import setup_testing_defaults

from django.core.wsgi import get_wsgi_application

if TYPE_CHECKING:
    from wsgiref.types import WSGIEnvironment

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

logger = logging.getLogger(__name__)

application = get_wsgi_application()


def warm_up_application() -> None:
    """
    Load the code that Django loads on the first request, such as the URLconf and the GraphQL schema.

    uWSGI imports this module in the master process and forks the workers from it,
    so the first request of a new worker does not wait for this code to load.
    """
    from django.conf import settings
    from django.core.cache import close_caches
    from django.db import connections
    from django.urls import reverse
    from graphene_django.settings import graphene_settings

    try:
        graphene_settings.SCHEMA  # noqa: B018

        # Sentry does not trace the liveness path, and the view does not use the database or the cache.
        environ: WSGIEnvironment = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": reverse("liveness_check"),
            "HTTP_HOST": _allowed_host(settings.ALLOWED_HOSTS),
        }
        setup_testing_defaults(environ)
        response = application(environ, _ignore_start_response)
        response.close()

    except Exception:
        logger.exception("Could not warm up the WSGI application.")

    # Each forked worker must open its own connections, not share one from the master.
    connections.close_all()
    close_caches()


# Internals


def _allowed_host(allowed_hosts: list[str]) -> str:
    # Django rejects a request with a host that is not allowed and logs a security warning.
    for host in allowed_hosts:
        if host != "*":
            return host.removeprefix(".")
    return "localhost"


def _ignore_start_response(_status: str, _headers: list[tuple[str, str]], _exc_info: Any = None) -> Any:
    return None


warm_up_application()
