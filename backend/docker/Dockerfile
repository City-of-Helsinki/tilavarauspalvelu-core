FROM helsinki.azurecr.io/ubi10/python-314-minimal-gdal:latest AS base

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
    && microdnf install -y --setopt=install_weak_deps=0 \
      gettext \
      libcurl-minimal \
      libpq \
    && microdnf clean all \
    && rm -rf /var/cache/dnf \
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
ARG VENV_ROOT=/opt/app-root
ARG DEPS=main,admin,celery

# Install build dependencies
# - gcc, gcc-c++, and make: for building uWSGI
# - python3.14-devel: for Python extension headers
# - curl-minimal: for installing poetry
# - pcre2-devel: for uWSGI internal routing support
# - libpq-devel: for building psycopg2
RUN microdnf install -y --setopt=install_weak_deps=0 \
      gcc \
      gcc-c++ \
      python3.14-devel \
      curl-minimal \
      git \
      libcurl-devel \
      pcre2-devel \
      libpq-devel \
      make \
    && microdnf clean all \
    && rm -rf /var/cache/dnf

# Setup environment variables for poetry.
ENV POETRY_HOME=/usr/pypoetry
ENV POETRY_CACHE_DIR=/tmp/poetry-cache
ENV PATH=$POETRY_HOME/bin:$PATH
ENV VIRTUAL_ENV=$VENV_ROOT
ENV PATH=$VENV_ROOT/bin:$PATH
ENV POETRY_VIRTUALENVS_CREATE=false
# Disable parallel installer to avoid out-of-memory errors in Azure Pipelines.
ENV POETRY_INSTALLER_PARALLEL=false

# Install poetry.
RUN curl -sSL https://install.python-poetry.org | POETRY_VERSION=2.5.1 python -

# Copy poetry files.
COPY poetry.lock pyproject.toml /

# Install production dependencies into the UBI Python environment.
RUN poetry install --no-root --only "$DEPS"

# Build the uWSGI Sentry alarm plugin against the installed uWSGI binary.
RUN cd /tmp && "$VENV_ROOT/bin/uwsgi" --build-plugin https://github.com/City-of-Helsinki/uwsgi-sentry


FROM base AS build-static

# Setup build time variables.
# Old variables need to be redeclared after "from" statements so that defaults can be used.
ARG PROJECT_ROOT=/tvp
ARG VENV_ROOT=/opt/app-root

# Change working directory to project directory.
WORKDIR $PROJECT_ROOT

# Copy project files and virtualenv.
COPY . .
COPY --from=builder $VENV_ROOT $VENV_ROOT

# Use the UBI Python environment.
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
ARG VENV_ROOT=/opt/app-root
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

# Use the UBI Python environment.
ENV PATH=$VENV_ROOT/bin:$PATH \
    VIRTUAL_ENV=$VENV_ROOT

# Compile translations.
RUN \
    DJANGO_SETTINGS_ENVIRONMENT="Build" \
    python manage.py compilemessages -l fi -l sv -x "$VENV_ROOT"

# Run as a non-root user by default. OpenShift can replace this UID with an arbitrary UID.
USER 1001:0

# Expose port for uWSGI.
EXPOSE 8000

ENTRYPOINT ["/tvp/docker/entrypoint.sh"]
