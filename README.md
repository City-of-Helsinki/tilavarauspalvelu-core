# Tilavarauspalvelu

[![Maintainability Rating]][Maintainability Rating Link]
[![Reliability Rating]][Reliability Rating Link]
[![Security Rating]][Security Rating Link]
[![Coverage]][Coverage Link]
[![License]][License Link]

[Maintainability Rating Link]: https://sonarcloud.io/summary/new_code?id=City-of-Helsinki_tilavarauspalvelu-core
[Maintainability Rating]: https://sonarcloud.io/api/project_badges/measure?project=City-of-Helsinki_tilavarauspalvelu-core&metric=sqale_rating
[Reliability Rating Link]: https://sonarcloud.io/summary/new_code?id=City-of-Helsinki_tilavarauspalvelu-core
[Reliability Rating]: https://sonarcloud.io/api/project_badges/measure?project=City-of-Helsinki_tilavarauspalvelu-core&metric=reliability_rating
[Security Rating Link]: https://sonarcloud.io/summary/new_code?id=City-of-Helsinki_tilavarauspalvelu-core
[Security Rating]: https://sonarcloud.io/api/project_badges/measure?project=City-of-Helsinki_tilavarauspalvelu-core&metric=security_rating
[Coverage Link]: https://sonarcloud.io/summary/new_code?id=City-of-Helsinki_tilavarauspalvelu-core
[Coverage]: https://sonarcloud.io/api/project_badges/measure?project=City-of-Helsinki_tilavarauspalvelu-core&metric=coverage
[License Link]: https://github.com/City-of-Helsinki/tilavarauspalvelu-core/blob/main/LICENSE
[License]: https://img.shields.io/badge/license-MIT-blue.svg

This repository contains the new space and resource [reservation platform] for City of Helsinki,
colloquially known as "Varaamo". In Varaamo, citizens of Helsinki can make reservations for spaces
and resources owned by the City of Helsinki.

This project replaces the [old Varaamo] platform.
For more detailed information, please refer to the [Tilavarauspalvelu page in Confluence]
(accessible to the City of Helsinki organization only).

[reservation platform]: https://varaamo.hel.fi/
[old Varaamo]: https://github.com/City-of-Helsinki/varaamo
[Tilavarauspalvelu page in Confluence]: https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/pages/887029864/

---

**Table of Contents:**
- [Setup](#setup)
  - [Requirements](#requirements)
  - [Setup backend](#setup-backend)
  - [Setup frontend](#setup-frontend)
- [Docker](#docker)
  - [Addresses](#addresses)
  - [Backend settings](#backend-settings)
  - [Frontend settings](#frontend-settings)
  - [Development setup](#development-setup)
- [Backend](#backend)
  - [Tech Stack](#tech-stack)
  - [Integrations](#integrations)
  - [Local backend setup](#local-backend-setup)
  - [Linting](#linting)
  - [Testing](#testing)
  - [Updating dependencies](#updating-dependencies)
  - [Background tasks](#background-tasks)
  - [Authentication](#authentication)
  - [Static files](#static-files)
  - [Image cache](#image-cache)
  - [Translations](#translations)
  - [Debugging](#debugging)
- [Frontend](#frontend)
  - [Tech Stack](#tech-stack-1)
  - [Applications](#applications)
  - [Codegen](#codegen)
  - [Linting](#linting-1)
  - [Testing](#testing-1)
  - [Updating dependencies](#updating-dependencies-1)
  - [Translations](#translations-1)
  - [Scripts](#scripts)
  - [Common Issues](#common-issues)

---

## Setup

These instructions will set you up for local development the backend running in Docker
and frontend running locally. If you want to run the backend without Docker,
see the [backend](#backend) section.

### Requirements

- Docker
  - Ubuntu: https://docs.docker.com/engine/install/ubuntu/
  - Mac: https://docs.docker.com/desktop/setup/install/mac-install/
  - Windows: https://docs.docker.com/desktop/setup/install/windows-install/
- Node version manager
  - Ubuntu: https://github.com/nvm-sh/nvm
  - Mac: `brew install nvm`
  - Windows: https://github.com/coreybutler/nvm-windows
- just
  - Ubuntu: `sudo apt-get install just` (Ubuntu 24.04 or newer)
  - Mac: `brew install just`
  - Windows: `choco install just` (using [chocolatey])

[chocolatey]: https://chocolatey.org/install

### Setup backend

1. Create the env files for Docker. This makes `backend/.env.docker` from `backend/.env.example`.

```sh
just stack env
```

2. Build and run backend with Docker. The command stays in the foreground with the logs.
See [Docker](#docker) for the other ways to run the services.

```sh
just run
```

You should now be able to open Django admin panel at `localhost:8000/admin/`.
GraphQL endpoint is at `localhost:8000/graphql/`.

To generate test data, follow the steps below.

1. Connect to running container.

```sh
just bash
```

2. Generate test data.

```sh
just generate
```

### Setup frontend

1. Install correct Node version.

```sh
nvm use
```

2. Enable corepack. Node includes corepack, but it is not enabled by default.
Corepack installs the pnpm version set in `frontend/package.json`.

```sh
corepack enable
```

3. Install dependencies.

```sh
just fe install
```

4. Add pre-commit hooks

```sh
# IMPORTANT run in the repo root
pnpx husky frontend/.husky
```

5. Copy `.env.example` to `.env.local`.

```sh
just setup
```

6. Run codegen

```sh
just fe codegen
```

7. Start the frontend.

```sh
just fe dev
```

You should now be able to open the customer frontend at `localhost:3000` and the staff frontend at `localhost:3001/kasittely`.

## Docker

The Docker Compose setups run the full service: the database, Redis,
the backend, the Celery worker and scheduler, the customer UI and the staff UI.

| Setup | File | Use |
|-------|------|-----|
| Development | `docker-compose.yml` in the repository root | Run the local source code. The code reloads when a file changes. |

The commands are in [`stack.just`](stack.just). Run `just stack` to see them.

### Addresses

| Service | Address |
|---------|---------|
| Customer UI | http://localhost:3000 |
| Staff UI | http://localhost:3001/kasittely |
| Backend | http://localhost:8000 |
| Gateway | http://localhost:8080 for the customer UI, http://localhost:8080/kasittely for the staff UI |
| Database | `127.0.0.1:5555` |
| Redis | `127.0.0.1:6379` |
| Mailpit | http://localhost:8025 for the emails that the backend sends |

The setups use the same ports. Run only one of them at a time.

### Backend settings

The backend uses the `Docker` settings environment. This environment reads its settings only from a `.env` file.
It does not read container environment variables. The setups mount `backend/.env.docker` as `/tvp/.env`.
`just stack env` makes `backend/.env.docker` from `backend/.env.example` without the database and Redis addresses.
Then the `Docker` settings environment uses its own defaults, which point to the `db` and `redis` containers.
The backend sends its emails to the `mailpit` container. [Mailpit](https://mailpit.axllent.org/) does not send them on.
Open http://localhost:8025 to read them. Mailpit keeps them in memory, so a restart removes them.
Add the secrets you need, for example `TUNNISTAMO_ADMIN_SECRET` for login. To make the file again, remove it and run `just stack env`.

### Frontend settings

In the development setup, the frontends read `apps/<app>/.env.local` from the source code mount, as `next dev` does on the host.
`just stack env` runs `just setup`, which makes these files from the examples if they do not exist.
A variable in the container environment has priority over the same variable in a `.env` file.

The frontends use two backend URLs:

| Variable | Used by | Server environments | Local development |
|----------|---------|---------------------|-------------------|
| `TILAVARAUS_API_URL` | The server side rendering and the proxy, for their own requests to the backend | The backend URL | `http://localhost:8000` |
| `NEXT_PUBLIC_LOCAL_API_URL` | The browser, and the redirects that the browser follows | Empty | `http://localhost:8000` |

When `NEXT_PUBLIC_LOCAL_API_URL` is empty, the browser sends its backend requests to paths on its own origin, for example `/graphql/`.
On the servers, the gateway sends these paths to the backend. Next.js writes the value into the build, so a change needs a restart of `next dev`.
Do not set it in an image build. If your `.env.local` is older than this variable, add it from `.env.example`.

The staff UI links to some pages of the customer UI. `NEXT_PUBLIC_LOCAL_CUSTOMER_URL` works in the same way.
It is empty on the server environments, where the customer UI is on the same origin. In local development it is `http://localhost:3000`.

### Development setup

The development setup has three profiles. Without a profile, only the database and Redis start.

| Profile | Services |
|---------|----------|
| `backend` | The backend, the Celery worker, the Celery scheduler and Mailpit |
| `frontend` | The customer UI and the staff UI. Needs the `backend` profile. |
| `frontend-release` | The customer UI and the staff UI in production mode. Needs the `backend` profile. Use it in place of `frontend`. |

```sh
just stack up             # The backend and the frontends
just stack up-release     # The backend and the frontends in production mode
just stack up-backend     # The backend only. Run the frontends on the host with "just fe dev".
just stack services       # The database and Redis only. Run the backend on the host.
```

`up` and `up-backend` build the images and stay in the foreground with the logs. Stop them with Ctrl+C.
The other commands, for example `just stack down -v`, give their extra arguments to `docker compose`.
For a command that has no recipe, use `just stack compose`.

- The backend mounts `backend/` as `/tvp`. Django runserver reloads the code when a file changes.
- The frontends mount `frontend/`. `next dev` reloads the code when a file changes.
- Compose watch rebuilds the backend, the worker and the scheduler when `pyproject.toml` or `poetry.lock` changes.
  Compose watch skips the files in `backend/.dockerignore`, which lists the Dockerfile. After a change to the Dockerfile, run `just stack build`.
- Compose watch restarts the backend, the worker and the scheduler when `backend/.env.docker` changes. This needs Docker Compose 2.32 or later.
- Celery does not reload code. After a change to task code, run `just stack restart worker scheduler`.
- The `frontend-release` profile runs `next build` and then `next start`. Use it to test the pages that Next.js makes at build time,
  for example the 404 and 500 pages. The code does not reload. After a change, run `just stack restart customer-release` or `staff-release`.
  The staff UI builds after the customer UI. Each build uses 4 threads. To change that, set `FRONTEND_BUILD_THREADS`,
  for example `FRONTEND_BUILD_THREADS=2 just stack up-release`.
- The `frontend-install` service installs the frontend dependencies and generates the GraphQL types. Then it stops.
  After a change to `pnpm-lock.yaml` or `tilavaraus.graphql`, run `just stack install`.
- The containers keep their own `node_modules` and `.next` in volumes. The packages on the host can be for another platform.
- `backend/local_settings.py` applies, because the backend mounts the full `backend/` directory.
- The backend and the frontends run as the host user, so the files that they create in the source code belong to you.
  Examples are new migrations, the generated GraphQL types and `next-env.d.ts`.
  The `just stack` commands set `HOST_UID` and `HOST_GID` from `id`. With a plain `docker compose` command, set them yourself.
  Otherwise the user is `1000:1000`. For a root shell in the backend, run `just stack exec --user root backend bash`.

A plain `docker compose` command in the repository root sees only the services of the active profiles.
Without a profile, that is the database and Redis. `just stack up` uses the `backend` and `frontend` profiles. The other `just stack` commands use all profiles.
To choose the profiles, set `COMPOSE_PROFILES`, for example `COMPOSE_PROFILES=backend just stack up`
or `COMPOSE_PROFILES=backend,frontend docker compose up`.

To add test data, run `just stack manage create_test_data`.

#### Network

The frontends use two backend URLs. See [Frontend settings](#frontend-settings).
The server side rendering uses `TILAVARAUS_API_URL` in the frontend containers.
The browser uses `NEXT_PUBLIC_LOCAL_API_URL` on the host.
Both are `http://localhost:8000` in `apps/<app>/.env.local`, and the containers and the host use the same file.
So `http://localhost:8000` must be the backend both on the host and in the frontend containers.
On the host, the backend container publishes port 8000.
The frontends share the network namespace of the `frontend-net` service. That service publishes the frontend ports
and forwards `localhost:8000` to the backend container.

The `gateway` service runs [Caddy](https://caddyserver.com/) and puts the backend and the frontends behind one address,
as on the server. Use it to test code that uses relative URLs, for example the error pages, where the browser
can send GraphQL requests to `/graphql/`. The routes are in [`docker/Caddyfile`](docker/Caddyfile).
When you add a backend path to `backend/config/urls.py`, add it to the Caddyfile too.
The backend must allow `http://localhost:8080` in `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS`.
`backend/.env.example` has it. If you made `backend/.env.docker` before, add it there.

#### Error testing

The error testing setup puts a chaos proxy in front of the backend. The proxy can add delays, drop connections
and return errors. It adds [`docker-compose.chaos.yml`](docker-compose.chaos.yml) to the development setup.
The proxy is [`docker/chaos-proxy.mjs`](docker/chaos-proxy.mjs). It needs Docker Compose 2.24.4 or later.

The proxy has two channels with their own faults:

| Channel | Traffic |
|---------|---------|
| `ssr` | The server side rendering of the frontend containers |
| `client` | The browser, on `localhost:8000` and through the gateway |

```sh
just stack up-chaos                                          # Start the setup. Add COMPOSE_PROFILES=backend,frontend-release for the release frontends.
just stack chaos ssr '{"delayMs": 1000, "jitterMs": 2000}'   # 1 to 3 s delay for the server side rendering
just stack chaos client '{"path": "/graphql/", "dropEvery": 5}'  # Close every 5th GraphQL connection of the browser
just stack chaos both '{"errorRate": 0.2, "errorStatus": 502}'   # 502 for 20 % of the requests
just stack chaos both '{"errorForSeconds": 30, "errorStatus": 503}'  # 503 for all requests for 30 seconds
just stack chaos-status                                      # Show the faults and the request counts
just stack chaos-reset                                       # Remove all faults. Add ssr or client for one channel.
just stack down-chaos                                        # Remove the containers before you go back to "just stack up"
```

`just stack chaos` changes only the settings that you give. The settings are:

| Setting | Default | Effect |
|---------|---------|--------|
| `path` | `/` | Faults apply only to requests whose path starts with this |
| `delayMs` | `0` | Fixed delay before the request continues |
| `jitterMs` | `0` | Random extra delay from 0 to this value |
| `dropEvery` | `0` | Close the connection without a response on every Nth request. The count starts from the change. |
| `errorRate` | `0` | Share of the requests, from 0 to 1, that get `errorStatus` |
| `errorStatus` | `503` | Status of the injected errors |
| `errorForSeconds` | | All requests get `errorStatus` for this time. It is not kept as a setting. |

The delay comes before the drop or the error, so a slow failure is possible too.
The proxy logs each drop and each injected error. They show in the output of `just stack up-chaos` with the prefix `chaos`.

## Backend

### Tech Stack

- [PostgreSQL] (with the [PostGIS] extension) for database needs
- [Redis] for in-memory caching
- [Celery] for scheduling and background task handling
- [Poetry] for dependency management
- [Django] as the web framework
- [Graphene] as the GraphQL framework

[PostgreSQL]: https://www.postgresql.org/
[PostGIS]: https://postgis.net/
[Redis]: https://redis.io/
[Celery]: https://docs.celeryq.dev/en/stable/index.html
[Poetry]: https://python-poetry.org/
[Django]: https://www.djangoproject.com/
[Graphene]: https://github.com/graphql-python/graphene-django

### Integrations

- Authentication with [Helsinki Tunnistus]
- Profile data from [Helsinki Profile]
- Opening hours from [Aukiolosovellus]
- Unit information from [Toimipisterekisteri]
- Payments are handled by [Helsinki Web Shop]
- Access codes handled by [Pindora]
- Emails are sent using [relay.hel.fi]

[Helsinki Tunnistus]: https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/pages/419463195/
[Helsinki Profile]: https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/pages/236060735/
[Aukiolosovellus]: https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/pages/162758954/
[Toimipisterekisteri]: https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/pages/8502673414/
[Helsinki Web Shop]: https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KYV/overview
[Pindora]: https://www.pindora.fi/
[relay.hel.fi]: https://helsinkisolutionoffice.atlassian.net/wiki/spaces/platta/pages/7725416472/

### Local backend setup

These instructions will set up the backend for local development without Docker.
This is mainly for backend developers, as it requires more dependencies and setup.

> Windows users:
>
> Some of the dependencies used by the project are not available for Windows.
> We recommend using [WSL2] running Ubuntu for local development.

[WSL2]: https://docs.microsoft.com/en-us/windows/wsl/install

Requirements:

- CPython (check `pyproject.toml` for version)
- [Poetry] (latest version)
- [PostgreSQL] (with the [PostGIS] extension) (version 13 or newer)
- [Redis] (version 7 or newer)
- [GDAL] (version compatible with Django, check their documentation for more info)
  - Ubuntu: `sudo apt-get install gdal-bin`
  - Mac: `brew install gdal`
- [gettext]
  - Ubuntu: `sudo apt-get install gettext`
  - Mac: `brew install gettext`

[Poetry]: https://python-poetry.org/
[PostgreSQL]: https://www.postgresql.org/
[PostGIS]: https://postgis.net/
[Redis]: https://redis.io/
[GDAL]: https://gdal.org/index.html
[gettext]: https://www.gnu.org/software/gettext/

> Installation instructions for dependencies will vary based on your OS and can
> change over time, so please refer to the official documentation for each dependency
> on how to set them up correctly.

Now, follow the steps below in the `backend` directory.

1. Copy `.env.example` to `.env`.

```shell
cp .env.example .env
```

> This file contains environment variables used by the project. You can modify these
> to suit your local development environment.

2. Copy `local_settings_example.py` to `local_settings.py`.

```shell
cp local_settings_example.py local_settings.py
```

> These can be used to modify settings for local development without changing the main settings file.

3. Create a virtual environment & install dependencies.

```shell
poetry install
```

4. Add pre-commit hooks

```shell
poetry run pre-commit install
```

5. Run migrations

```shell
poetry run python manage.py migrate
```

6. Generate test data

```shell
poetry run python manage.py create_test_data
```

7. Start the server

```shell
poetry run manage.py runserver localhost:8000
```

Backend should now be running at `localhost:8000`.

> Since the backend is not in the root of the project, the source path is not correct for linting out of the box.
> Fixing this is specific to your IDE, but here are some setups for popular ones:
>
> PyCharm: Right click on the `backend` folder and select "Mark Directory as" and then select "Sources Root".
>
> VSCode: In your workspace settings (`.vscode/settings.json`), add the following:
>
> ```json
> {
>     "python.analysis.extraPaths": [
>         "$(workspaceFolder)/backend"
>     ]
> }
> ```

### Linting

It's recommended to set up [Ruff] linting and formatting support in your editor.

[Ruff]: https://docs.astral.sh/ruff/editors/setup/

### Testing

Tests are run with `pytest`.

Some flags that can save time when running tests:

- To skip slow-running tests: `pytest --skip-slow`
- To retain test database between runs: `pytest --reuse-db`
- To skip migration-checks at the start of tests: `pytest --no-migrations`
- To run tests in parallel: `pytest -n 8 --dist=loadscope` (=8 cores, use `-n auto` to use all available cores)

You can use a `pytest.ini` file to set up flags for local development.

### Updating dependencies

Dependencies are managed by [Poetry]. Normally, they are automatically updated by [dependabot]
without any manual intervention (given updates don't fail any automated tests).

[Poetry]: https://python-poetry.org/
[dependabot]: https://github.com/dependabot

However, if you want to update them manually, you should first check all
outdated dependencies by running:

```shell
poetry show -o
```

Then pin the **_exact_** new versions for all outdated dependencies
in the `pyproject.toml` file. Next, create a new lock file by running:

```shell
poetry lock
```

And finally, update to the new versions by running:

```shell
poetry update
```

### Background tasks

Scheduled & background tasks are run with [Celery].

[Celery]: https://github.com/celery/

When developing locally, you can run these tasks in a Celery worker with `just be celery`.
This uses the filesystem as the message broker.
You'll need to create queue and processed folders according to the
`CELERY_QUEUE_FOLDER_OUT`, `CELERY_QUEUE_FOLDER_IN`, `CELERY_PROCESSED_FOLDER`
environment variables (see `.env.example`).

If you want to run background tasks synchronously without Celery, set the environment variable
`CELERY_TASK_ALWAYS_EAGER` to `True`. Scheduled tasks still need the worker in order to run.

### Authentication

Authentication is handled by [Helsinki Tunnistus] Keycloak using the [django-helusers] library.
You'll need to get the `TUNNISTAMO_ADMIN_SECRET` from the [Azure Pipelines library]
or from a colleague and set that in your `.env` file.

[Helsinki Tunnistus]: https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/pages/419463195/
[django-helusers]: https://github.com/City-of-Helsinki/django-helusers
[Azure Pipelines library]: https://dev.azure.com/City-of-Helsinki/tilavarauspalvelu/_library?itemType=VariableGroups

For development, you can also use local user accounts. Generated test data includes a superuser
named `tvp` with password `tvp`. You can log in with these credentials at the admin panel.

Authentication in application is managed using session cookies.

### Static files

Static files are served by the [Whitenoise] package.
These are all files that are not uploaded by the users in Django Admin pages.

[Whitenoise]: https://whitenoise.evans.io/en/stable/

Media files are served by the [uWSGI static files implementation], offloaded to threads.
These are all files uploaded by users in Django Admin pages.

[uWSGI static files implementation]: https://uwsgi-docs.readthedocs.io/en/latest/StaticFiles.html

### Image cache

In production, [Varnish cache] is used for reservation unit and purpose images.
When new image is uploaded, existing images are removed from the cache.

[Varnish cache]: https://varnish-cache.org/

In settings there are four configurations:
- `IMAGE_CACHE_ENABLED` = Toggle caching on/off
- `IMAGE_CACHE_VARNISH_HOST` = Varnish hostname
- `IMAGE_CACHE_PURGE_KEY` = Secret key for doing purge requests
- `IMAGE_CACHE_HOST_HEADER` = `Host` header value in purge request

### Translations

Translations are handled by Django's built-in translation system.
GitHub Actions CI will check that all translations are up-to-date during PRs.

To update translations, run `just be translations`. This will add any missing translations
and remove any removed translations from the `.po` files located in the `locale` directory.
After filling in the translations, run `just be translate` to compile the `.po` files to `.mo` files.
The `.mo` will be used by Django to display translations. This compilation step is part of the
Dockerfile build process, so you don't need to commit the `.mo` files.

For model field translations, we use [django-modeltranslation].
The package has integrations in all the relevant parts of the project
(serializers, admin, etc.). See code for more details.

[django-modeltranslation]: https://django-modeltranslation.readthedocs.io/en/latest/

### Anonymized database copy

The `scrub_database_copy` management command removes the personal data from a restored copy of the production database.
Never run it on the production database. Run it only on a copy that nobody uses yet.

Steps:

1. Restore a dump of the production database into a separate database.
2. Run the command against that database with `DATABASE_COPY_SCRUB_ENABLED=true`.
   Give the name of the database with `--database-name`. The command stops if it does not match the database of the settings.
   Use `--dry-run` first. It prints the row counts and rolls back.
3. Dump the scrubbed database. Share only this dump.

What the command does:

- It deletes all rows of the audit logs, the personal info view logs, the social auth rows, the logout events, the emails and the Celery task results.
- It keeps every user and their roles, so that the data keeps the shape of production.
  It replaces the names, emails, usernames and passwords, keeps only the year of the birth date,
  and gives new values to the external user IDs.
- Staff users, superusers and users with a role keep their login ID (`User.uuid`). They can log in to the copy with their roles.
- It replaces the personal fields of reservations, reservation series, applications, application sections,
  payment orders and reservation statistics. It also does this for staff and blocked reservations.
- It gives new values to the IDs that link rows to Verkkokauppa and to other external systems.
  The new IDs match between tables, so that the statistics still point to the same users, reservations and series.

Limits:

- The copy is **pseudonymous**, not anonymous. It is still personal data under the GDPR.
  The rows of one person stay linked through their user. The primary keys are the same as in production,
  so anyone with access to production can link a row in the copy to the real person.
- So use the copy only where processing personal data is allowed: in City-controlled environments with limited access,
  for example staging, local development, performance testing and bug investigation.
- Do not give the copy to AI tools or to other external services. A dataset for these uses needs a separate anonymous version.
- Exact times, units and reservation series can still single out a person with outside knowledge.
  Times are not rounded.
- A person who is erased from production stays in the copy until the copy is made again. Make it again regularly.
- The copy keeps the production rows that point to external systems, such as Verkkokauppa products,
  Hauki resources and image files. They do not work against the test services of other environments.

### Debugging

The `local_settings.py` file added during setup can be used to change settings
locally that are not configurable using environment variables.
See documentation for [django-environment-config] for more details.

[django-environment-config]: https://mrthearman.github.io/django-environment-config/

## Frontend

### Tech Stack

- [React] as a frontend framework
- [NextJs] for SSR and routing
- [Helsinki Design System] for common React components
- [Styled Components] for styling (CSS) components
- [React Hook Form] for forms
- [Zod] for form schema validation
- [Apollo GraphQL client] for communicating with the backend GraphQL API
- [Codegen GraphQL] for generating typed queries

[React]: https://react.dev/
[NextJs]: https://nextjs.org/
[Helsinki Design System]: https://hds.hel.fi/
[Styled Components]: https://styled-components.com/
[Zod]: https://zod.dev/
[React Hook Form]: https://react-hook-form.com/
[Apollo GraphQL client]: https://www.apollographql.com/
[Codegen GraphQL]: https://the-guild.dev/graphql/codegen

### Applications

Frontend is divided into two different applications one for customers and one for staff users.
These are in `apps/` directory and common code for them is in `packages/`. The frontend
commands and dependencies are managed as a `pnpm` monorepo.

### Codegen

Codegen is used to generate Typescript types from GraphQL queries.

Codegen needs to be run if either the backend schema or any frontend GQL query changes.

Uses the schema file `tilavaraus.graphql` in the repo root and crawls the frontend code for `gql` tagged strings. Then generates Typescript types for them.

Update GraphQL schema and types for all apps.
```sh
just fe codegen
```

Run in [watch mode](https://the-guild.dev/graphql/codegen/docs/getting-started/development-workflow#watch-mode) for all apps.
```sh
just fe codegen-watch
```

Watch mode has some issues with changes in `packages/ui` not propagated to the `apps`.
Also when switching branches it might hit an unrecoverable error.
In those cases running `just fe codegen` first fixes the issue.

Can be run for individual apps with

```sh
# customer ui
just fe codegen-customer
# staff ui
just fe codegen-staff
# common ui package
just fe codegen-ui
```

### Linting

Linting is done with three different tools:

- [oxlint] as a general linter. It also does the type check.
- [oxfmt] for formatting
- [stylelint] for CSS linting

[oxlint]: https://oxc.rs/docs/guide/usage/linter.html
[oxfmt]: https://oxc.rs/docs/guide/usage/formatter.html
[stylelint]: https://stylelint.io/

CI runs all lints. The husky hooks run them locally:

- pre-commit lints all files, because the type check needs the whole project. Then it fixes and formats only the staged files.
- post-checkout runs `pnpm install` and codegen after a branch checkout.

Run oxlint and the type check.
```sh
just fe lint
# automatic fixing
just fe lint-fix
```

Run oxfmt on all files.
```sh
just fe format
# check only
just fe format-check
```

Run stylelint.
```sh
just fe lint-css
```

### Testing

Tests are run using `vitest`.

Run all tests once.
```sh
just fe test
```

Run tests in [watch mode](https://vitest.dev/guide/cli.html#vitest-watch). Watch mode runs one package at a time.
```sh
# customer
just fe test-watch customer
# staff
just fe test-watch staff
# common
just fe test-watch ui
```

Run all tests with coverage.
```sh
just fe test-coverage
```

### Updating dependencies

Frontend dependencies are managed using `pnpm` monorepo. [dependabot] will normally open pull requests for them.

[pnpm]: https://pnpm.io/
[dependabot]: https://github.com/dependabot

For manual update of packages. You can check outdated packages with
```sh
just fe outdated
```

To update a specific package.
```sh
# minor version
just fe update {package_name}
# major version
just fe update {package_name}@latest
```

### Translations

Translations are done using `i18next` package that uses one `.json` file per translation namespace.
These are stored in `public/locales/` for both apps. Common translations need to be duplicated
between the apps (i.e. components that are in `packages/ui/` require duplicated translations for both app).

Translations are loaded using `next-i18next` that automatically picks the correct `.json` files to load per page.

### Scripts

All frontend commands are in `frontend/justfile`. List them with
```sh
just fe help
```

Most of them use `pnpm -r` to run the same script in all packages that contain that script.
The output goes to standard output. Normally this is what you want.
But if you have 100 lint errors in both apps, the errors are mixed together.

In these cases you can run the package script directly with the `--filter` flag. `{package_name}` is the subpath e.g. `staff` for `apps/staff`.
```sh
cd frontend
# only that package
pnpm --filter {package_name} run {command}
# only that package and its dependencies
pnpm --filter {package_name}... run {command}
```

#### Other commands

Pluck graphql queries from frontend code as `graphql` files per app and store them in `/gql-pluck-output/`.
```sh
just fe gql-pluck
```

Interactive tool to remove package caches `node_modules`. Useful if other commands are not working (broken dependencies).
```sh
just fe clean
```

Build and start the app in production mode. Useful for testing the production build locally.
```sh
just fe build
just fe start
```

Production builds `just fe build` breaks local caches. If restarting development server doesn't work then
```sh
cd frontend
rm -rf apps/customer/.next apps/staff/.next
```

#### Adding a new command

If the command should be run inside a package.

- Add the script to all needed `package.json` of the individual packages.
- Add a recipe that runs `pnpm -r run $cmd` to `frontend/justfile`
- Run the command `just fe $cmd`

If only needed on the root package.

- Add the `$cmd` recipe directly to `frontend/justfile`
- Run the command `just fe $cmd`

### Common Issues

#### Don't find query in the network tab

If the query is done on the server side (i.e. in `getServerSideProps`) you won't find it in the network tab.

#### Getting 404 on valid page load

Probably an SSR error. These are not visible in the browser.
Check the console logs in the terminal where `just fe dev` is running.

#### Max complexity error on graphql query

Adding a new relation or a fragment to a graphql query often requires modifiying the backend allowed complexity for that
endpoint. Find the `max_complexity` for that specific endpoint in the backend code and increase it by one till it doesn't error anymore.
Remember to run backend in watch mode or `just run` after each change.

Max complexity is a security measure, but the default `10` is low compared to the complexity of a lot of the frontend queries.
