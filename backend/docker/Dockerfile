FROM ghcr.io/city-of-helsinki/tilavarauspalvelu-core-base:python-3.14-slim-trixie AS base

# Make sure we build as the root user.
USER root

# Setup environment variables.
ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONFAULTHANDLER=1 \
    PYTHONHASHSEED=random

# Setup build time variables.
ARG PROJECT_ROOT=/tvp
ARG STATIC_ROOT=/srv/static
ARG MEDIA_ROOT=/media

# Setup common dependencies and create required directories.
RUN echo "Install common dependencies" \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
      gdal-bin \
      gettext \
      libcurl4 \
      libpq5 \
      postgresql-client \
      just \
      rsync \
    && apt-get clean \
    && echo "Create project directory" \
    && mkdir -p "$PROJECT_ROOT" \
    && chmod g=u "$PROJECT_ROOT" \
    && echo "Create directories for static files" \
    && mkdir -p "$STATIC_ROOT" \
    && chmod g=u "$STATIC_ROOT" \
    && mkdir -p "$MEDIA_ROOT" \
    && chmod g=u "$MEDIA_ROOT" \
    && echo "Create celery broker directories and set permissions" \
    && mkdir -p /broker \
    && mkdir -p /broker/queue \
    && mkdir -p /broker/processed \
    && chmod g+rw /broker \
    && chmod g+rw /broker/queue \
    && chmod g+rw /broker/processed \
    && echo "Done"


FROM base AS builder

# Setup build time variables.
# Old variables need to be redeclared after "from" statements so that defaults can be used.
ARG PROJECT_ROOT=/tvp
ARG VENV_ROOT=$PROJECT_ROOT/venv
# Comma-separated dependency groups from pyproject.toml. The main dependencies are always installed.
ARG DEPS=admin,celery

# Install build dependencies
# - build-essential: for building uWSGI
# - libpcre2-dev: for uWSGI internal routing support
# - libpq-dev: for building psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      git \
      libcurl4-openssl-dev \
      libpcre2-dev \
      libpq-dev \
    && apt-get clean

# Install uv.
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv

# Setup environment variables for uv.
# - Install into the virtualenv at VENV_ROOT and use the Python of the base image.
# - Copy the files, because the uv cache is not kept in the image.
# - Install one package at a time to avoid out-of-memory errors in Azure Pipelines.
ENV UV_PROJECT_ENVIRONMENT=$VENV_ROOT \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=python \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_CONCURRENT_INSTALLS=1

# Copy uv files.
COPY uv.lock pyproject.toml /

# Activate virtualenv by setting some environment variables.
ENV PATH=$VENV_ROOT/bin:$PATH \
    VIRTUAL_ENV=$VENV_ROOT

# Install the dependencies into the virtualenv. The project itself is not installed.
RUN cd / \
    && uv sync --locked --no-install-project --no-default-groups \
      $(echo "$DEPS" | tr ',' '\n' | sed '/^$/d; s/^/--group /') \
    && rm -rf /root/.cache/uv

# Build the uWSGI Sentry alarm plugin against the installed uWSGI binary.
RUN cd /tmp && "$VENV_ROOT/bin/uwsgi" --build-plugin https://github.com/City-of-Helsinki/uwsgi-sentry


FROM base AS build-static

# Setup build time variables.
# Old variables need to be redeclared after "from" statements so that defaults can be used.
ARG PROJECT_ROOT=/tvp
ARG VENV_ROOT=$PROJECT_ROOT/venv

# Change working directory to project directory.
WORKDIR $PROJECT_ROOT

# Copy project files and virtualenv.
COPY . .
COPY --from=builder $VENV_ROOT $VENV_ROOT

# Activate virtualenv by setting some environment variables.
ENV PATH=$VENV_ROOT/bin:$PATH \
    VIRTUAL_ENV=$VENV_ROOT

# Collect static files.
RUN \
    DJANGO_SETTINGS_ENVIRONMENT="Build" \
    python manage.py collectstatic --clear --no-input --verbosity=2


FROM base AS production

# Setup build time variables.
# Old variables need to be redeclared after "from" statements so that defaults can be used.
ARG PROJECT_ROOT=/tvp
ARG VENV_ROOT=$PROJECT_ROOT/venv
ARG STATIC_ROOT=/srv/static

# Change working directory to project directory.
WORKDIR $PROJECT_ROOT

# Copy project files, virtualenv, and static files.
# Give ownership and permissions to root group to support running with arbitrary user IDs.
# https://docs.openshift.com/container-platform/4.11/openshift_images/create-images.html#:~:text=Support%20arbitrary%20user%20ids
COPY --chown=root:root --chmod=774 . .
COPY --chown=root:root --chmod=774 --from=builder $VENV_ROOT $VENV_ROOT
COPY --chown=root:root --chmod=774 --from=build-static $STATIC_ROOT $STATIC_ROOT
COPY --from=builder /tmp/sentry_plugin.so /tvp/sentry_plugin.so

# Activate virtualenv by setting some environment variables.
ENV PATH=$VENV_ROOT/bin:$PATH \
    VIRTUAL_ENV=$VENV_ROOT

# Compile translations.
RUN \
    DJANGO_SETTINGS_ENVIRONMENT="Build" \
    python manage.py compilemessages -l fi -l sv -x "$VENV_ROOT"

# Expose port for uWSGI.
EXPOSE 8000

ENTRYPOINT ["/tvp/docker/entrypoint.sh"]
