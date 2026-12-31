# Backend testing

## General rules

Tests verify behavior through public interfaces, not implementation details.
A good test survives when the code underneath changes and breaks when the user behavior changes.

Prefer integration-style tests that exercise real code paths through _public interfaces only_.
A test describes _what_ the system does, not _how_ it does it. If you cannot test an internal detail
through the public interface, simplify instead of testing internals.

Never widen a module's public interface to make it testable.
Do not drop the leading underscore from a name and do not add a new entry point, just so a test can reach it.
Reach the behavior through the public interface that already exists, or change the design until the behavior has one.

## Assertions

Don't assert with a partial substring check when the value's structure or order matters.
A substring match still passes if parts are reordered, duplicated, or a neighboring field is broken.

Prefer exact equality. When part of the value is non-deterministic,
assert the deterministic parts exactly and use an anchored regex
(`re.fullmatch`) for the whole string, with a narrow wildcard only
where the value is genuinely unpredictable.

Note: `pytest.raises(..., match=...)` does an unanchored regex *search*,
so it silently accepts a partial match of the raised exception message.
Use `tests/helpers.py::exact()` to pin the full message. Only fall back
to a partial or unescaped regex when the message genuinely contains a
non-deterministic part.

## Structure

Follow [backend code style](./backend-code-style.md).

Use a `# ── Section name ──` comment to group related tests, and one for
the helpers block at the top of the file. Group new tests with the
existing tests that exercise the same behavior, don't just append at the
end of the file.

The section comment and the test name carry the description.
Rename the test if it does not say what it checks.
Do not add comments inside a test body, unless the code is complex enough to need one.
The comment rules in [backend code style](./backend-code-style.md) apply to tests too.

Before adding a test, check whether an existing test already covers the
same behavior. Remove or merge true duplicates.

## Settings

Use the `settings` fixture to override settings for a test.

## Running tests

Run tests with the `just be test*` recipes from the repository root. Give the test paths and other pytest options as arguments.
The recipes reuse the test database and run tests in parallel. Run `just help` to see the full list and what each recipe skips.

- `just be test`: the default. Skips slow tests and migration tests, and runs without migrations.
- `just be test-all`: also runs slow tests.
- `just be test-migrate`: runs with migrations, so it also runs the migration tests.
- `just be test-migrations`: runs only the migration tests.
- `just be test-fresh`: creates the test database again with migrations first.
- `just be test-frontend-query`: runs only the frontend query tests. Read the "Database" section first.

A run without migrations skips the tests under `tests/test_migrations/`.
Run `just be test-migrations` after you change a migration or a model.

## Database

Store tests run against a real Postgres. Assume the database is running first,
and only start it with `just services` if you get database connection related
errors during testing.

The `just be test*` recipes reuse the test database. `tests/plugins.py` creates it again when model or migration files change.
Use `just be test-fresh` to create it again by hand.

Read a row back before asserting on it. A factory keeps the values it was seeded with,
so it cannot show what the code under test changed.

Permission tests must read the row back too. Check that an allowed call changed the data
and that a denied call left it as it was. A check on `has_errors` alone is not enough.

To run tests in parallel on one machine, give each run its own database.
Set `TOX_PARALLEL_ENV=<name>` before `just be test`. The test database is then named `test_tvp_<name>`.
Without it, two runs share `test_tvp` and one can drop the database under the other.

Frontend query tests are skipped in a normal run. Run them as the CI does:
run `just fe gql-pluck`, then `poetry run python manage.py defragment_frontend_queries`
in `backend/`, then `just be test-frontend-query`.
Old output from `gql-pluck` makes all of them fail. Run it again after you change a query.

## Mocking

Mock at system boundaries only: external APIs, time, randomness, file system or databases
when a real instance isn't practical. Never mock internal implementation details.
If something is hard to test without mocking internals, redesign the interface.

## Freezing time

Freeze time only with `freeze_time` from `tests/helpers.py`, as a decorator or in a `with` block. It can be nested.
It uses `time-machine` for the Python clock, and sets the offset of the database clock that `utils.db.Now` reads.

- Do not use `time_machine.travel`, `@pytest.mark.time_machine` or the `time_machine` fixture.
  They do not set the offset, so the database keeps the real time and queries with `Now` give wrong results.
  Ruff bans the import. The pytest options turn off the plugin, so the marker and the fixture give an error.
- Do not use `move_to()` or `shift()`. They change the Python clock, but not the offset.
  `freeze_time` yields nothing, so mypy rejects them. Use a new `with freeze_time(...)` block for each time.

## Types

mypy checks test functions like the rest of the code. Annotate every parameter and the return type.

- Read the mock of a patched method with `as_mock(Class.method)` from `tests/helpers.py`.
  mypy sees the original method, not the mock.
- Use `anonymous_user()` from `tests/helpers.py` when the code needs an anonymous user.
- Narrow an optional value with `assert value is not None`.
  Read the one row that a test created with `.get()`, not `.first()`.
- Read the redirect target from `response["Location"]`. The test client response type has no `url`.
- To check a lookup property in the database, annotate it under its own name, such as `orm_status=L("status")`.
  The property name itself hides the property for mypy.
