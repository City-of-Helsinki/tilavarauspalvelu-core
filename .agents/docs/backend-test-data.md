# Backend test data

Frontend developers and testers build on the test data that the backend makes.
They do not make their own data by hand. So a backend change that adds a new state is not done
until that state is _reachable_ in the test data. A state is reachable when a row exists that makes
the API return it, and a user can open it in the UI without editing the database.

## Data sets

All modules are in `backend/tilavarauspalvelu/management/commands/data_creation/`.

| Data set         | Entry point                                   | Users                         | Test                                          |
|------------------|-----------------------------------------------|-------------------------------|-----------------------------------------------|
| Dev data         | `main.py::create_test_data`                   | Developers, local and dev env | `tests/test_utils/test_create_test_data.py`   |
| Robot data       | `create_robot_test_data.py`                   | End to end tests              | `tests/test_rest_api/test_create_robot_test_data.py` |
| Manual test data | `create_manual_test_data.py`                  | Testers, manual test rounds   | `tests/test_utils/test_create_manual_test_data.py` |

The backend team owns the dev data and keeps it reachable for the frontend team.
The rules in `What needs test data` apply to the dev data only.

The automation tester owns the robot data and the manual test data.
A backend change keeps them working as before and adds no new cases to them.
Fix them only when the change breaks them, for example when a new required field or validator rejects their rows.
The robot data cannot import factories, see the note at the top of its module.

## What needs test data

Each of these changes needs at least one reachable row for each case that the UI shows differently:

- A new model, or a new field that the API returns.
- A new enum value or choice.
- A new branch in behavior. Give each side of the branch its own row.
  Examples: free and paid, with and without price options, each application form type.
- A new precondition on a user, a unit or a reservation unit.
  Check that the existing test users and objects still pass it.
  Example: an age check needs test users with a date of birth that passes it, and one that fails it.
- A change to the values or order of data that users pick from, such as a list of options.

A change can also make existing test data wrong. A new validator can reject it, or a new rule can hide it.
Fix the existing rows in the same change.

## Tests

`test_create_test_data` checks only that every model has rows. That does not prove a case is reachable.
For each new case, add an assertion that a row for that case exists, for example a filter for the new value.
The price option check for application rounds at the end of the test is an example.

## Review

1. List each change in the target that matches a rule in `What needs test data`.
2. For each item, find the rows in the dev data that make each case reachable.
   The step is done when every case has a row and an assertion, or a finding.
3. Check that the change does not break the robot data or the manual test data.
4. Report each missing row, missing assertion or broken data set as a finding.
   Name the case and the data set module where the fix belongs.
