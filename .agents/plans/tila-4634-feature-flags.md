# TILA-4634: Runtime feature flags

Ticket: https://helsinkisolutionoffice.atlassian.net/browse/TILA-4634

The decisions were made on 2026-11-19 and 2026-11-27. The steps S1 to S5 are done on the branch.
The work continues on branch `TILA-4634/feature-flags`, on top of the WIP commit `ca8ff07eb`.

## Why we build our own version

The ticket says: "If django-waffle does not support Django 6, build our own small version with the same design."

- django-waffle 5.0.0 is from 2025-06-12. It has no Django 6 support. The project uses Django 6.0.
- The main branch of waffle still tests only Django 5.2.
- On Django 6.1, the waffle admin gives a deprecation warning.
  The issue is open: https://github.com/django-waffle/django-waffle/issues/598
  The fix was closed without a merge: https://github.com/django-waffle/django-waffle/pull/599
- We used a small part of waffle. We turned off or hid the rest:
  the admin pages, migrations, switches, samples, percent, testing, languages and rollout.
- The waffle user rules do not match Varaamo. The backend does not use Django auth groups.
  `is_staff` only gives access to the Django admin. Staff UI users have roles, and waffle cannot target roles.

## Decisions

The IDs match the grilling sessions.

- **Q2.** `PAYMENT_ORDERS_FOR_HANDLED_RESERVATIONS_ENABLED` stays an env setting.
- **Q4.** The doc is in `.agents/docs/feature-flags.md`, with one pointer line in `AGENTS.md`.
- **Q6.** Feature flags are in the "System" group of the admin.
- **Q7, Q8.** A flag has a start time. From that time, the flag is on for everyone. "Off for everyone" still wins.
- **Q9.** The first read of a missing flag creates its row, with the state "Use the rules".
- **Q11.** The rules are: on or off for everyone, the start time, and a list of users.
  Add more rules only when a real feature needs them.
- **Q12.** Backend code reads flags in GraphQL, Celery tasks and management commands.
  So the check takes an optional user, not a request.
- **Q13.** A/B testing needs its own code to split users. It is not part of this work.
- **Q14.** Developers and the product owner change flags in the admin. The admin must be clear for the product owner.
- **Q15.** All flag names are in one Python enum. GraphQL shows them as an enum.
- **Q16.** We build our own version and remove django-waffle.
- **Q18.** A "Superusers" checkbox turns the flag on for superusers. It is off by default.
- **Q19.** One choice field "State" with three values: "Off for everyone", "Use the rules", "On for everyone".
- **Q20.** One Redis key holds all flags as plain data. A save, a delete or a change to the user list
  clears the key after the commit. The key also expires after the default cache timeout.
- **Q21.** GraphQL field `activeFeatureFlags: [FeatureFlagName!]!` for the current user.
- **Q22.** The frontend fetches the flags once in `_app.getInitialProps` on the server.
  Client-side navigation reuses that value, the same way as `envConfig`. A change shows on the next full page load.
- **Q23.** No other env toggles move. They switch an integration for each environment.
- **Q24.** To remove a flag, delete its row in the admin after the deploy.
- **Q25.** The check functions are in `backend/tilavarauspalvelu/services/feature_flags.py`.
  `FeatureFlagName` is a `TextChoices` in `backend/tilavarauspalvelu/enums.py`.
- **Q26.** An autouse fixture in `backend/tests/conftest.py` deletes the flag cache key before each test.
- **Q27.** The doc tells when to use a flag, and how to add, turn on, test and remove a flag.
- **Q28.** The admin has no add button and no custom list actions. The name is read-only.
  The state can be changed in the list.
- **Q29.** The enum starts with a permanent `EXAMPLE_FLAG`, because GraphQL does not allow an empty enum.
- **Q30.** New commits go on top of the WIP commit. They are folded before the PR.
- **Q31.** `backend/poetry.lock` and `backend/pyproject.toml` are copied back from main to remove waffle.
- **Q32.** `0198_feature_flag.py` is deleted. A new `0199_feature_flag` comes after
  `0198_sales_item_unique_material_and_main_ledger_account`.
- **Q33.** `FeatureFlagProvider` and `useFeatureFlag(name): boolean` are in `frontend/packages/ui`.

## Problems in the WIP commit that this plan fixes

- **M1.** Waffle's `superusers` field is on by default. So every new flag was on for superusers. Fixed by Q18.
- **M2.** The rules `groups` and `staff` do not match Varaamo users. Fixed by Q11.
- **M3.** A check needed an HTTP request. Fixed by Q12.
- **M4.** A check returned `bool | None`. The new check returns `bool`.
- **M5.** Waffle has no Django 6 support. Fixed by Q16.
- **M6.** Hidden waffle columns still changed the result. The new model does not have them.
- **M7.** With `MIGRATION_MODULES = {"waffle": None}`, tests had waffle tables that production did not have.
  Fixed by Q16.
- **M8.** The branch had two 0198 migrations. Fixed by Q32.

## Design

### Model `FeatureFlag`

| Field                      | Type                                | Notes                                                      |
|----------------------------|-------------------------------------|------------------------------------------------------------|
| `name`                     | `CharField(100)`, unique            | No model choices. They would need a migration per flag.    |
| `note`                     | `TextField`, blank                  |                                                            |
| `state`                    | `CharField`, `FeatureFlagState`     | Default "Use the rules".                                   |
| `active_for_everyone_from` | `DateTimeField`, null               |                                                            |
| `active_for_superusers`    | `BooleanField`                      | Default `False`.                                           |
| `users`                    | `ManyToManyField(User)`, blank      |                                                            |
| `created`, `modified`      | `DateTimeField`                     | `auto_now_add` and `auto_now`.                             |

### Rules

`feature_flag_is_active(name, user=None) -> bool` checks in this order:

1. No row: create the row with the state "Use the rules" (Q9). Return `False`.
2. State "Off for everyone": return `False`.
3. State "On for everyone": return `True`.
4. The start time is set and is now or in the past: return `True`.
5. The superusers rule is on and the user is a superuser: return `True`.
6. The user is in the user list: return `True`.
7. Return `False`.

`active_feature_flags(user) -> list[FeatureFlagName]` checks each enum value, so all rows exist soon after a deploy.

## Steps

Each step is one commit.

1. **S1. Model without waffle.**
   - Remove waffle from `INSTALLED_APPS` and remove the `WAFFLE_*` settings and `MIGRATION_MODULES`.
   - Copy `backend/poetry.lock` and `backend/pyproject.toml` back from main.
   - Rewrite `FeatureFlag` with the fields above.
   - Add `FeatureFlagName` with `EXAMPLE_FLAG`, and `FeatureFlagState`, to `backend/tilavarauspalvelu/enums.py`.
   - Delete `0198_feature_flag.py` and make `0199_feature_flag`.
   - Update the admin, the factory and the `.po` files.
2. **S2. Check service and tests.**
   - Add `backend/tilavarauspalvelu/services/feature_flags.py` with the rules, auto-create, the cache and the clear after commit.
   - Add the autouse fixture to `backend/tests/conftest.py`.
   - Add the tests in `backend/tests/test_services/test_feature_flags.py`.
3. **S3. GraphQL.** Add `activeFeatureFlags` and its tests. Update the schema file.
4. **S4. Frontend.**
   - Run codegen.
   - Add `FeatureFlagProvider` and `useFeatureFlag` to `frontend/packages/ui`.
   - Fetch the flags in `_app.getInitialProps` in the customer app and the staff app.
5. **S5. Doc.** Write `.agents/docs/feature-flags.md` and add the pointer line to `AGENTS.md`.
6. **S6. Checks.** Run the backend tests for the changed areas, mypy, the linters,
   and the frontend type check and tests.

Before writing code in a step, read the backend and frontend docs that `AGENTS.md` lists for that step.
