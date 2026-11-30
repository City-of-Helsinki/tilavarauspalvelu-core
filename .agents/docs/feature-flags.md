# Feature flags

A feature flag turns a feature on or off at runtime, without a deploy.
Developers and the product owner change flags in the Django admin, under "System".

The code is in `backend/tilavarauspalvelu/services/feature_flags.py`
and `frontend/packages/ui/src/components/FeatureFlagProvider.tsx`.

## Flag or env setting

- Use a flag to release a feature to some users first, or at a set time, or to turn it off fast.
- Use an env setting to switch an integration for each environment, such as a test API or a mock.

## Rules

The admin field "State" decides first:

- "Off for everyone" turns the flag off. It wins over every other rule.
- "On for everyone" turns the flag on.
- "Use the rules" turns the flag on when one of these is true:
  - The time "Active for everyone from" is now or in the past.
  - "Superusers" is selected and the user is a superuser.
  - The user is in the user list.

## Add a flag

1. Add the name to `FeatureFlagName` in `backend/tilavarauspalvelu/enums.py`.
2. Run `just be schema`, then `just fe codegen`.
3. In the backend, check the flag with `feature_flag_is_active(FeatureFlagName.MY_FLAG, user=user)`.
   Leave out `user` in code that has no user, such as a Celery task.
4. In the frontend, check the flag with `useFeatureFlag(FeatureFlagName.MyFlag)`.

The first read creates the row in the admin with the state "Use the rules". The flag is off until someone changes it.
No data migration is needed.

A flag is not a security control. The code behind a flag is in the client JS, also when the flag is off.
The backend must check the flag and the permissions itself.

Load a large feature behind a flag with `next/dynamic`. Then the browser loads its code only when the flag is on.

## Timing

All flags are in one cache key. A save in the admin clears the key after the commit.
The key also expires after the default cache timeout.
A request that reads the database just before a save can fill the key again with the old values.
The change then shows only after the timeout, which is 5 minutes.

The frontend fetches the flags once, on the server, in `_app.getInitialProps`.
A change shows in the browser on the next full page load.

## Tests

The autouse fixture `_clear_feature_flag_cache` in `backend/tests/conftest.py` clears the cache before each test.

- Create the flag with `FeatureFlagFactory.create(name=FeatureFlagName.MY_FLAG.value, ...)` before the first read.
- Change a flag after a read inside `django_capture_on_commit_callbacks(execute=True)`, so the cache is cleared.
- In frontend tests, wrap the component in `<FeatureFlagProvider activeFeatureFlagList={[FeatureFlagName.MyFlag]}>`.

## Remove a flag

1. Remove every check of the flag, keep the code path that the flag turned on, and remove the name from `FeatureFlagName`.
2. Run `just be schema`, then `just fe codegen`.
3. After the deploy, delete the row of the flag in the admin.

Keep `EXAMPLE_FLAG` in the enum. GraphQL does not allow an empty enum.
